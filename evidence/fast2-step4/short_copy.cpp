#include "short_copy.h"
#include "ax_fast.h"

#include <algorithm>

namespace {

constexpr uint32_t min_match = 8;
constexpr size_t output_tail = AXF_ROOM;
constexpr size_t literal_tail = 32;
static_assert(AXF_MIN_DIST >= 32);

template<bool Short>
AXF_INLINE bool direct_tokens(const uint8_t* tokens, uint32_t& index, uint32_t count,
                              uint8_t* begin, uint8_t*& out, const uint8_t*& literal) {
    for (; count; --count, ++index) {
        const uint32_t word = axf_rd32(tokens + 4ull * index);
        const uint32_t ll = word & 63u, mc = (word >> 6) & 63u, dist = (word >> 12) + AXF_MIN_DIST;
        if (AXF_UNLIKELY(ll == 63 || mc == 63)) break;
        if constexpr (Short) {
            if (AXF_LIKELY(ll <= 16)) axf_cp16(out, literal);
            else {
                axf_cp32(out, literal);
                if (ll > 32) axf_cp32(out + 32, literal + 32);
            }
        } else {
            axf_cp32(out, literal);
            if (ll > 32) axf_cp32(out + 32, literal + 32);
        }
        out += ll;
        literal += ll;
        if (AXF_UNLIKELY(size_t(out - begin) < dist)) return false;
        const uint32_t match = mc + min_match;
        if constexpr (Short) {
            if (AXF_LIKELY(match <= 32)) axf_cp32(out, out - dist);
            else axf_cpw(out, out - dist, match);
        } else axf_cpw(out, out - dist, match);
        out += match;
    }
    return true;
}

bool decode_block(const uint8_t* src, size_t size, uint8_t* dst, size_t length) {
    if (size < AXF_BHDR + AXF_PAD) return false;
    const uint32_t count = axf_rd32(src), extra = axf_rd32(src + 4), tail = axf_rd32(src + 8);
    if (AXF_BHDR + 4ull * count + extra + AXF_PAD > size) return false;
    const uint8_t* const tokens = src + AXF_BHDR;
    const uint8_t* extension = tokens + 4ull * count;
    const uint8_t* literal = extension + extra;
    const uint8_t* const extension_end = literal;
    const uint8_t* const literal_end = src + size - AXF_PAD;
    uint8_t* out = dst;
    uint8_t* const out_end = out + length;

    for (uint32_t index = 0; index < count;) {
        const size_t out_room = out_end - out, lit_room = literal_end - literal;
        const size_t hot_out = out_room >= output_tail ? (out_room - output_tail) / AXF_ROOM : 0;
        const size_t hot_lit = lit_room >= literal_tail ? (lit_room - literal_tail) / 62 : 0;
        const size_t hot = std::min({size_t(count - index), hot_out, hot_lit});
        // A direct token consumes at most 62 literal bytes and fits in
        // AXF_ROOM output bytes including wide-copy slack. The extra tails
        // are untouched by the short-copy run. The stock guard can use pad.
        if (hot) {
            if (!direct_tokens<true>(tokens, index, hot, dst, out, literal)) return false;
        } else {
            const size_t stock = std::min({size_t(count - index), out_room / AXF_ROOM, lit_room / 62 + 1});
            if (!direct_tokens<false>(tokens, index, stock, dst, out, literal)) return false;
        }
        if (AXF_UNLIKELY(literal > literal_end)) return false;
        if (index == count) break;

        // Same checked copy behavior as stock for escapes and block edges.
        const uint32_t word = axf_rd32(tokens + 4ull * index++);
        uint32_t ll = word & 63u;
        const uint32_t mc = (word >> 6) & 63u, dist = (word >> 12) + AXF_MIN_DIST;
        int bad = 0;
        if (ll == 63) ll += axf_ext(&extension, extension_end, &bad);
        if (bad || ll > size_t(literal_end - literal) || ll > size_t(out_end - out)) return false;
        if (size_t(out_end - out) >= ll + 32ull) axf_cpw(out, literal, ll);
        else memcpy(out, literal, ll);
        out += ll;
        literal += ll;
        if (dist > size_t(out - dst)) return false;
        const uint32_t match = mc == 63 ? AXF_COPY + 1 + axf_ext(&extension, extension_end, &bad) : mc + min_match;
        if (bad || match > size_t(out_end - out)) return false;
        if (size_t(out_end - out) >= match + 32ull) axf_cpw(out, out - dist, match);
        else {
            for (uint32_t copied = 0; copied < match;) {
                const uint32_t chunk = std::min(match - copied, dist);
                memcpy(out + copied, out + copied - dist, chunk);
                copied += chunk;
            }
        }
        out += match;
    }

    if (tail != size_t(literal_end - literal) || tail != size_t(out_end - out)) return false;
    memcpy(out, literal, tail);
    return true;
}

} // namespace

bool short_copy_decode(const uint8_t* input, size_t input_size, uint8_t* output, size_t output_size) {
    axf_arc_t archive;
    if (axf_open(input, input_size, &archive) != 0 || archive.orig != output_size || archive.mm != min_match) return false;
    for (uint32_t block = 0; block < archive.nb; ++block) {
        const uint64_t begin = axf_boff(&archive, block), end = axf_boff(&archive, block + 1);
        if (!decode_block(archive.data + begin, end - begin, output + uint64_t(block) * archive.bs,
                          axf_block_len(&archive, block))) return false;
    }
    return true;
}
