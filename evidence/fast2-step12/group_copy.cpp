// Reuse A's token fallback, vector copies and validated archive layout.
#include "wide_copy.cpp"

namespace {

template <unsigned N>
AXF_INLINE __m128i load_commands(const uint8_t* commands) {
    static_assert(N == 2 || N == 4);
    if constexpr (N == 2) return _mm_loadl_epi64(reinterpret_cast<const __m128i*>(commands));
    else return _mm_loadu_si128(reinterpret_cast<const __m128i*>(commands));
}

AXF_INLINE bool group_fits(__m128i commands, size_t produced) {
    const auto ll = _mm_and_si128(commands, _mm_set1_epi32(63));
    const auto mc = _mm_and_si128(_mm_srli_epi32(commands, 6), _mm_set1_epi32(63));
    const auto distances = _mm_srli_epi32(commands, 12);
    // Only use bytes available before the group. Matches legal solely after
    // a preceding token or literal advance go through the checked path.
    const auto available = _mm_set1_epi32(static_cast<int>(produced) - static_cast<int>(AXF_MIN_DIST));
    const auto bad_lengths = _mm_or_si128(_mm_cmpgt_epi32(ll, _mm_set1_epi32(literal_width)),
                                         _mm_cmpgt_epi32(mc, _mm_set1_epi32(match_width - min_match)));
    const auto bad = _mm_or_si128(bad_lengths, _mm_cmpgt_epi32(distances, available));
    return _mm_testz_si128(bad, bad);
}

AXF_INLINE void copy_token(Block& block, uint32_t token) {
    const unsigned ll = token & 63u;
    const unsigned ml = ((token >> 6) & 63u) + min_match;
    const unsigned distance = (token >> 12) + AXF_MIN_DIST;
    literal16(block.out, block.literal);
    block.literal += ll;
    const auto match = block.out + ll;
    match32(match, match - distance);
    block.out = match + ml;
}

template <unsigned N>
AXF_INLINE bool copy_group(Block& block) {
    const auto commands = load_commands<N>(block.control);
    const size_t produced = block.out - block.begin;
    if (AXF_UNLIKELY(!group_fits(commands, produced))) return false;
    copy_token(block, static_cast<uint32_t>(_mm_cvtsi128_si32(commands)));
    copy_token(block, static_cast<uint32_t>(_mm_extract_epi32(commands, 1)));
    if constexpr (N == 4) {
        copy_token(block, static_cast<uint32_t>(_mm_extract_epi32(commands, 2)));
        copy_token(block, static_cast<uint32_t>(_mm_extract_epi32(commands, 3)));
    }
    block.control += 4 * N;
    return true;
}

template <unsigned N>
bool grouped_block(const uint8_t* src, size_t size, uint8_t* dst, size_t length) {
    if (size < AXF_BHDR + AXF_PAD) return false;
    const uint32_t count = axf_rd32(src), extra = axf_rd32(src + 4), tail = axf_rd32(src + 8);
    if (AXF_BHDR + 4ull * count + extra + AXF_PAD > size) return false;
    const uint8_t* const commands = src + AXF_BHDR;
    const uint8_t* const extension = commands + 4ull * count;
    const uint8_t* const literal = extension + extra;
    Block block{commands, extension, literal, literal, src + size - AXF_PAD, dst, dst, dst + length};

    while (block.control < extension) {
        const size_t available = block.end - block.out;
        const size_t groups = std::min({
            size_t(extension - block.control) / (4 * N),
            available >= match_width ? (available - (match_width - 1)) / (N * (literal_width + match_width)) : 0,
            (size_t(block.literal_end - block.literal) + AXF_PAD) / (N * literal_width),
        });
        const uint8_t* const stop = block.control + 4 * N * groups;
        while (block.control < stop) {
            if (copy_group<N>(block)) continue;
            // The batch proof also covers these individual short copies.
            const uint8_t* const next = block.control + 4 * N;
            while (block.control < next && direct(block)) {}
            if (block.control != next) break;
        }
        if (AXF_UNLIKELY(block.literal > block.literal_end)) return false;
        if (block.control < extension && !checked(block)) return false;
    }

    if (block.extension != block.extension_end || tail != size_t(block.literal_end - block.literal) ||
        tail != size_t(block.end - block.out)) return false;
    memcpy(block.out, block.literal, tail);
    return true;
}

template <unsigned N>
bool grouped_archive(const uint8_t* input, size_t input_size, uint8_t* output, size_t output_size) {
    axf_arc_t archive;
    if (axf_open(input, input_size, &archive) != 0 || archive.orig != output_size || archive.mm != min_match) return false;
    for (uint32_t block = 0; block < archive.nb; ++block) {
        const uint64_t begin = axf_boff(&archive, block), end = axf_boff(&archive, block + 1);
        if (!grouped_block<N>(archive.data + begin, end - begin, output + uint64_t(block) * archive.bs,
                              axf_block_len(&archive, block))) return false;
    }
    return true;
}

} // namespace

bool group2_decode(const uint8_t* in, size_t stored, uint8_t* out, size_t bytes) {
    return grouped_archive<2>(in, stored, out, bytes);
}

bool group4_decode(const uint8_t* in, size_t stored, uint8_t* out, size_t bytes) {
    return grouped_archive<4>(in, stored, out, bytes);
}
