#include "fast7_variants.h"
#include "ax_fast.h"

#include <algorithm>
#include <immintrin.h>

namespace {

constexpr uint32_t min_match = 8;

AXF_INLINE uint32_t literals(uint32_t word) { return word & 63u; }
AXF_INLINE uint32_t match_code(uint32_t word) { return (word >> 6) & 63u; }
AXF_INLINE uint32_t distance(uint32_t word) { return (word >> 12) + AXF_MIN_DIST; }

// One read hint per direct token. Lookahead uses only this block's token words.
AXF_INLINE void hint_match(const uint8_t* word, uint8_t* block, size_t after, uint32_t left) {
    // Past the last token these reads can reach the extension stream or padding.
    // The per-block padding guarantees both reads physically fit, and left
    // prevents those bytes from becoming a hint. Guarded-run room bounds the
    // destination coordinate even for the furthest eligible lookahead.
    const uint32_t first = axf_rd32(word + 4);
    const uint32_t second = axf_rd32(word + 8);
    const uint32_t first_ll = literals(first), second_ll = literals(second);
    const uint32_t first_dist = distance(first), second_dist = distance(second);
    const size_t first_match = after + first_ll;
    const size_t second_match = first_match + match_code(first) + min_match + second_ll;
    const bool first_ok = (left >= 2) & (first_ll != 63) & (first_match >= first_dist);
    const bool second_ok = (left >= 3) & (first_ll != 63) & (match_code(first) != 63)
                           & (second_ll != 63) & (second_match >= second_dist);
    if (first_ok | second_ok) {
        const size_t offset = second_ok ? second_match - second_dist : first_match - first_dist;
        __builtin_prefetch(block + offset, 0, 3);
    }
}

#if FAST7_MASKED
AXF_INLINE void copy_masked(uint8_t* dst, const uint8_t* src, uint32_t len) {
    const __mmask64 mask = _bzhi_u64(UINT64_MAX, len);
    _mm512_mask_storeu_epi8(dst, mask, _mm512_maskz_loadu_epi8(mask, src));
}
#endif

template<bool Prefetch>
uint32_t decode_block(const uint8_t* src, size_t size, uint8_t* dst, uint32_t n) {
    if (size < AXF_BHDR + AXF_PAD) return 0;
    const uint32_t ntok = axf_rd32(src), next = axf_rd32(src + 4), tail = axf_rd32(src + 8);
    if (uint64_t(AXF_BHDR) + 4ull * ntok + next + AXF_PAD > size) return 0;
    const uint8_t* const tokens = src + AXF_BHDR;
    const uint8_t* extension = tokens + 4ull * ntok;
    const uint8_t* literal = extension + next;
    const uint8_t* const extension_end = literal;
    const uint8_t* const literal_end = src + size - AXF_PAD;
    uint8_t* out = dst;
    uint8_t* const out_end = dst + n;

    for (uint32_t i = 0; i < ntok;) {
        uint32_t left = std::min({size_t(ntok - i), size_t(out_end - out) / AXF_ROOM,
                                  size_t(literal_end - literal) / 62u + 1u});
        for (; left; --left, ++i) {
            const uint8_t* const position = tokens + 4ull * i;
            const uint32_t word = axf_rd32(position);
            const uint32_t ll = literals(word), mc = match_code(word), dist = distance(word);
#if FAST7_MASKED
            if (AXF_UNLIKELY((ll == 63) | (mc == 63))) break;
#else
            if (AXF_UNLIKELY(ll == 63 || mc == 63)) break;
#endif
            const uint32_t ml = mc + min_match;
            if constexpr (Prefetch) hint_match(position, dst, size_t(out - dst) + ll + ml, left);

#if FAST7_MASKED
            copy_masked(out, literal, ll);
#else
            axf_cp32(out, literal);
            if (ll > 32) axf_cp32(out + 32, literal + 32);
#endif
            out += ll;
            literal += ll;
            if (AXF_UNLIKELY(size_t(out - dst) < dist)) return 0;
            const uint8_t* const match = out - dist;
#if FAST7_MASKED
            // dist >= 64. The initial masked move has no source/destination
            // overlap. The residual can depend only on bytes just produced.
            copy_masked(out, match, ml);
            if (AXF_UNLIKELY(ml > 64)) copy_masked(out + 64, match + 64, ml - 64);
#else
            axf_cpw(out, match, ml);
#endif
            out += ml;
        }

        if (AXF_UNLIKELY(literal > literal_end)) return 0;
        if (i >= ntok) break;
        const uint32_t word = axf_rd32(tokens + 4ull * i++);
        uint32_t ll = literals(word);
        const uint32_t mc = match_code(word), dist = distance(word);
        int bad = 0;
        if (ll == 63) ll += axf_ext(&extension, extension_end, &bad);
        if (bad || size_t(literal_end - literal) < ll || size_t(out_end - out) < ll) return 0;
        if (size_t(out_end - out) >= size_t(ll) + 32) axf_cpw(out, literal, ll);
        else memcpy(out, literal, ll);
        out += ll;
        literal += ll;
        if (size_t(out - dst) < dist) return 0;
        const uint32_t ml = mc == 63 ? AXF_COPY + 1 + axf_ext(&extension, extension_end, &bad) : mc + min_match;
        if (bad || size_t(out_end - out) < ml) return 0;
        if (size_t(out_end - out) >= size_t(ml) + 32) axf_cpw(out, out - dist, ml);
        else {
            for (uint32_t copied = 0; copied < ml;) {
                const uint32_t count = std::min(ml - copied, dist);
                memcpy(out + copied, out + copied - dist, count);
                copied += count;
            }
        }
        out += ml;
    }
    if (size_t(literal_end - literal) != tail || size_t(out_end - out) != tail) return 0;
    memcpy(out, literal, tail);
    return n;
}

template<bool Prefetch>
bool decode(const uint8_t* input, size_t size, uint8_t* output, size_t length) {
    axf_arc_t archive;
    if (axf_open(input, size, &archive) != 0 || archive.orig != length || archive.mm != min_match) return false;
    for (uint32_t block = 0; block < archive.nb; ++block) {
        const uint64_t begin = axf_boff(&archive, block), end = axf_boff(&archive, block + 1);
        if (decode_block<Prefetch>(archive.data + begin, end - begin, output + uint64_t(block) * archive.bs,
                                  axf_block_len(&archive, block)) == 0) return false;
    }
    return true;
}

} // namespace

#if FAST7_MASKED
bool fast7_masked(const uint8_t* p, size_t n, uint8_t* out, size_t len) { return decode<false>(p, n, out, len); }
bool fast7_both(const uint8_t* p, size_t n, uint8_t* out, size_t len) { return decode<true>(p, n, out, len); }
#else
bool fast7_control(const uint8_t* p, size_t n, uint8_t* out, size_t len) { return decode<false>(p, n, out, len); }
bool fast7_prefetch(const uint8_t* p, size_t n, uint8_t* out, size_t len) { return decode<true>(p, n, out, len); }
#endif
