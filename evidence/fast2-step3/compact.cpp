#include "compact.h"
#include "ax_fast.h"

#include <algorithm>
#include <immintrin.h>

namespace {

constexpr char magic[8] = {'A', 'C', 'E', 'C', 'M', 'P', '1', '\0'};

bool take_uleb(const uint8_t*& p, const uint8_t* end, uint32_t& length) {
    // One block contains at most 1 MiB, so three payload groups suffice.
    for (unsigned shift = 0; shift < 21; shift += 7) {
        if (p == end) return false;
        const unsigned byte = *p++;
        length += (byte & 127u) << shift;
        if (byte < 128) return true;
    }
    return false;
}

bool decode_block(const uint8_t* src, size_t size, uint8_t* dst, size_t length) {
    if (size < AXF_BHDR + AXF_PAD) return false;
    const uint32_t commands = axf_rd32(src), control_size = axf_rd32(src + 4), tail = axf_rd32(src + 8);
    if (control_size > size - AXF_BHDR - AXF_PAD || commands > control_size) return false;
    const uint8_t* control = src + AXF_BHDR;
    const uint8_t* const control_end = control + control_size;
    const uint8_t* literal = control_end;
    const uint8_t* const literal_end = src + size - AXF_PAD;
    uint8_t* out = dst;
    uint8_t* const out_end = dst + length;
    uint32_t previous_distance = 0;

    for (uint32_t i = 0; i < commands;) {
        // A direct token uses at most six control bytes and 134 literal
        // bytes. Its maximum combined output plus wild-copy slack is 320.
        const size_t run = std::min({size_t(commands - i), size_t(control_end - control) / 6,
                                     size_t(literal_end - literal) / 134, size_t(out_end - out) / 320});
        for (size_t remaining = run; remaining; --remaining, ++i) {
            // Any overread across the control boundary is in this block's
            // literal area or 64-byte pad. Unused bytes do not affect cursors.
            const uint64_t word = axf_rd64(control);
            const uint32_t command = uint8_t(word);
            const uint32_t ll = command & 7u, match_code = (command >> 3) & 7u, width = command >> 6;
            const uint32_t literal_escape = ll == 7, match_escape = match_code == 7;
            const uint32_t extra = word >> (8 * (1 + width));
            const uint32_t lit_byte = uint8_t(extra) & (0u - literal_escape);
            const uint32_t match_byte = uint8_t(extra >> (literal_escape * 8)) & (0u - match_escape);
            const uint32_t distance = width ? _bzhi_u32(uint32_t(word >> 8), width * 8) + 1 : previous_distance;
            if (AXF_UNLIKELY(((lit_byte | match_byte) & 128u) || distance < 32)) break;
            const uint32_t literal_length = ll + lit_byte, match_length = match_code + 4 + match_byte;
            if (AXF_UNLIKELY(distance > size_t(out - dst) + literal_length)) return false;
            control += 1 + width + literal_escape + match_escape;
            previous_distance = distance;
            axf_cpw(out, literal, literal_length);
            out += literal_length;
            literal += literal_length;
            axf_cpw(out, out - distance, match_length);
            out += match_length;
        }

        if (i == commands) break;
        if (control == control_end) return false;
        const uint32_t command = *control++, width = command >> 6;
        uint32_t literal_length = command & 7u, match_length = ((command >> 3) & 7u) + 4;
        if (width) {
            if (size_t(control_end - control) < width) return false;
            uint32_t offset = 0;
            for (uint32_t byte = 0; byte < width; ++byte) offset |= uint32_t(*control++) << (8 * byte);
            previous_distance = offset + 1;
        }
        if (literal_length == 7 && !take_uleb(control, control_end, literal_length)) return false;
        if (match_length == 11 && !take_uleb(control, control_end, match_length)) return false;
        if (literal_length > size_t(literal_end - literal) || literal_length > size_t(out_end - out)) return false;
        memcpy(out, literal, literal_length);
        out += literal_length;
        literal += literal_length;
        if (previous_distance == 0 || previous_distance > size_t(out - dst) || match_length > size_t(out_end - out)) return false;
        for (uint32_t copied = 0; copied < match_length;) {
            const uint32_t count = std::min(match_length - copied, previous_distance);
            memcpy(out + copied, out + copied - previous_distance, count);
            copied += count;
        }
        out += match_length;
        ++i;
    }

    if (control != control_end || tail != size_t(literal_end - literal) || tail != size_t(out_end - out)) return false;
    memcpy(out, literal, tail);
    return true;
}

} // namespace

bool compact_decode(const uint8_t* input, size_t input_size, uint8_t* output, size_t output_size) {
    uint8_t header[68];
    if (input_size < sizeof(header) || memcmp(input, magic, sizeof(magic)) != 0) return false;
    memcpy(header, input, sizeof(header));
    memcpy(header, "ACEPX2\0\0", sizeof(magic));

    axf_arc_t archive;
    if (axf_open_header(header, &archive) != 0 || archive.orig != output_size || archive.mm != 4) return false;
    const uint64_t overhead = sizeof(header) + 8ull * (uint64_t(archive.nb) + 1);
    if (overhead > input_size || archive.payload != input_size - overhead) return false;
    archive.tab = input + sizeof(header);
    archive.data = input + overhead;
    if (axf_boff(&archive, 0) != 0 || axf_boff(&archive, archive.nb) != archive.payload) return false;
    uint64_t begin = 0;
    for (uint32_t block = 0; block < archive.nb; ++block) {
        const uint64_t end = axf_boff(&archive, block + 1);
        if (end < begin || end > archive.payload) return false;
        if (!decode_block(archive.data + begin, end - begin, output + uint64_t(block) * archive.bs, axf_block_len(&archive, block))) return false;
        begin = end;
    }
    return true;
}
