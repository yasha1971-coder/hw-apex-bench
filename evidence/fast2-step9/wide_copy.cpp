#include "wide_copy.h"
#include "ax_fast.h"

#include <algorithm>
#include <immintrin.h>

namespace {

constexpr unsigned min_match = 5;
constexpr unsigned literal_width = 16;
constexpr unsigned match_width = 32;
constexpr unsigned tokens_per_group = 4;
constexpr unsigned group_advance = tokens_per_group * (literal_width + match_width);
static_assert(AXF_MIN_DIST >= match_width);

AXF_INLINE void literal16(uint8_t* out, const uint8_t* in) {
    _mm_storeu_si128(reinterpret_cast<__m128i*>(out), _mm_loadu_si128(reinterpret_cast<const __m128i*>(in)));
}

AXF_INLINE void match32(uint8_t* out, const uint8_t* in) {
    _mm256_storeu_si256(reinterpret_cast<__m256i*>(out), _mm256_loadu_si256(reinterpret_cast<const __m256i*>(in)));
}

struct Block {
    const uint8_t* control;
    const uint8_t* extension;
    const uint8_t* const extension_end;
    const uint8_t* literal;
    const uint8_t* const literal_end;
    uint8_t* out;
    uint8_t* const begin;
    uint8_t* const end;
};

AXF_INLINE bool direct(Block& b) {
    const uint32_t token = axf_rd32(b.control);
    const unsigned ll = token & 63u;
    const unsigned ml = ((token >> 6) & 63u) + min_match;
    const unsigned distance = (token >> 12) + AXF_MIN_DIST;
    if (AXF_UNLIKELY(ll > literal_width || ml > match_width || size_t(b.out - b.begin) + ll < distance)) return false;
    literal16(b.out, b.literal);
    b.out += ll;
    b.literal += ll;
    match32(b.out, b.out - distance);
    b.out += ml;
    b.control += 4;
    return true;
}

bool checked(Block& b) {
    const uint32_t token = axf_rd32(b.control);
    b.control += 4;
    unsigned ll = token & 63u;
    const unsigned match_code = (token >> 6) & 63u;
    const unsigned distance = (token >> 12) + AXF_MIN_DIST;
    int bad = 0;
    if (ll == 63u) ll += axf_ext(&b.extension, b.extension_end, &bad);
    if (bad || size_t(b.literal_end - b.literal) < ll || size_t(b.end - b.out) < ll) return false;
    if (size_t(b.end - b.out) >= size_t(ll) + 32) axf_cpw(b.out, b.literal, ll);
    else memcpy(b.out, b.literal, ll);
    b.out += ll;
    b.literal += ll;
    if (size_t(b.out - b.begin) < distance) return false;
    const unsigned ml = match_code == 63u
        ? AXF_COPY + 1 + axf_ext(&b.extension, b.extension_end, &bad)
        : match_code + min_match;
    if (bad || size_t(b.end - b.out) < ml) return false;
    if (size_t(b.end - b.out) >= size_t(ml) + 32) axf_cpw(b.out, b.out - distance, ml);
    else {
        for (unsigned copied = 0; copied < ml;) {
            const unsigned span = std::min(ml - copied, distance);
            memcpy(b.out + copied, b.out + copied - distance, span);
            copied += span;
        }
    }
    b.out += ml;
    return true;
}

bool decode_block(const uint8_t* src, size_t size, uint8_t* dst, size_t length) {
    if (size < AXF_BHDR + AXF_PAD) return false;
    const uint32_t count = axf_rd32(src), extra = axf_rd32(src + 4), tail = axf_rd32(src + 8);
    if (AXF_BHDR + 4ull * count + extra + AXF_PAD > size) return false;
    const uint8_t* const commands = src + AXF_BHDR;
    const uint8_t* const extension = commands + 4ull * count;
    const uint8_t* const literal = extension + extra;
    Block b{commands, extension, literal, literal, src + size - AXF_PAD, dst, dst, dst + length};

    while (b.control < extension) {
        const auto available = size_t(b.end - b.out);
        // Every completed group advances at most 192 output and 64 literal bytes.
        // The extra 31 output bytes cover a final short match's full store.
        const size_t groups = std::min({
            size_t(extension - b.control) / (4 * tokens_per_group),
            available >= match_width ? (available - (match_width - 1)) / group_advance : 0,
            (size_t(b.literal_end - b.literal) + AXF_PAD) / (tokens_per_group * literal_width),
        });
        const uint8_t* const stop = b.control + 4 * tokens_per_group * groups;
        while (b.control < stop) {
            if (!(direct(b) && direct(b) && direct(b) && direct(b))) break;
        }
        if (AXF_UNLIKELY(b.literal > b.literal_end)) return false;
        if (b.control < extension && !checked(b)) return false;
    }

    if (b.extension != b.extension_end || tail != size_t(b.literal_end - b.literal) ||
        tail != size_t(b.end - b.out)) return false;
    memcpy(b.out, b.literal, tail);
    return true;
}

} // namespace

bool wide_copy_decode(const uint8_t* input, size_t input_size, uint8_t* output, size_t output_size) {
    axf_arc_t archive;
    if (axf_open(input, input_size, &archive) != 0 || archive.orig != output_size || archive.mm != min_match) return false;
    for (uint32_t block = 0; block < archive.nb; ++block) {
        const uint64_t begin = axf_boff(&archive, block), end = axf_boff(&archive, block + 1);
        if (!decode_block(archive.data + begin, end - begin, output + uint64_t(block) * archive.bs,
                          axf_block_len(&archive, block))) return false;
    }
    return true;
}
