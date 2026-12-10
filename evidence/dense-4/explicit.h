#pragma once

#include "fixed.h"

namespace dense4 {

constexpr char explicit_magic[8] = {'D', 'E', 'N', 'S', 'E', '4', 'E', '\n'};
constexpr unsigned explicit_header = 16;
constexpr unsigned match_width = 32, literal_width = 16, tokens_per_group = 4;
constexpr unsigned group_advance = tokens_per_group * (match_width + literal_width);
static_assert(dense1::min_distance >= match_width);

[[gnu::always_inline]] inline void literal16(uint8_t* out, const uint8_t* input) {
    _mm_storeu_si128(reinterpret_cast<__m128i*>(out), _mm_loadu_si128(reinterpret_cast<const __m128i*>(input)));
}

[[gnu::always_inline]] inline void match32(uint8_t* out, const uint8_t* input) {
    _mm256_storeu_si256(reinterpret_cast<__m256i*>(out), _mm256_loadu_si256(reinterpret_cast<const __m256i*>(input)));
}

inline uint16_t lengths(uint16_t descriptor) {
    const auto entry = dense1::entry(descriptor);
    return static_cast<uint16_t>(entry.literals | (entry.length << 4) | (entry.direct ? 0x8000 : 0));
}

struct ExplicitBlock {
    const uint8_t* control;
    const uint8_t* extension;
    const uint8_t* literal;
    uint8_t* out;
    const uint8_t* extension_end;
    const uint8_t* literal_end;
    uint8_t* begin;
    uint8_t* end;
};

[[gnu::always_inline]] inline bool explicit_direct(ExplicitBlock& b, const uint16_t* table, unsigned limit) {
    const unsigned token = dense1::read<uint32_t>(b.control);
    const unsigned shape = table[token & 255];
    const unsigned distance = (token >> 8) + dense1::min_distance;
    if (__builtin_expect(!(shape & 0x8000) || distance > limit, false)) return false;
    const unsigned ll = shape & 15, ml = (shape >> 4) & 127;
    literal16(b.out, b.literal);
    b.out += ll;
    b.literal += ll;
    match32(b.out, b.out - distance);
    b.out += ml;
    b.control += 4;
    return true;
}

inline bool copy_exact(uint8_t*& out, const uint8_t*& literal, unsigned ll, unsigned ml, unsigned distance,
                       uint8_t* begin, const uint8_t* end, const uint8_t* literal_end, unsigned window) {
    if (!(ll || ml) || literal_end - literal < ll || end - out < ll + ml ||
        (ml && (distance > window || distance > out - begin + ll))) return false;
    std::memcpy(out, literal, ll);
    out += ll;
    literal += ll;
    for (unsigned remaining = ml; remaining;) {
        const unsigned count = std::min(remaining, distance);
        std::memcpy(out, out - distance, count);
        out += count;
        remaining -= count;
    }
    return true;
}

[[gnu::noinline]] inline bool explicit_checked(ExplicitBlock& b, const uint16_t* table, unsigned window) {
    const unsigned token = dense1::read<uint32_t>(b.control);
    const unsigned code = token & 255;
    b.control += 4;
    unsigned shape = table[code];
    if (code == dense1::escape) {
        if (b.extension_end - b.extension < 2) return false;
        shape = lengths(dense1::read<uint16_t>(b.extension));
        b.extension += 2;
    }
    return copy_exact(b.out, b.literal, shape & 15, (shape >> 4) & 127, (token >> 8) + dense1::min_distance,
                      b.begin, b.end, b.literal_end, window);
}

[[gnu::noinline]] inline bool explicit_block(ExplicitBlock b, const uint8_t* control_end,
                                            const uint16_t* table, unsigned window) {
    while (b.control < control_end) {
        const size_t groups = std::min({size_t(control_end - b.control) / (4 * tokens_per_group),
            size_t(b.end - b.out) / group_advance,
            size_t(b.literal_end - b.literal) / (literal_width * tokens_per_group)});
        const uint8_t* const stop = b.control + 4 * tokens_per_group * groups;
        const unsigned limit = std::min(window, static_cast<unsigned>(b.out - b.begin));
        while (b.control < stop) {
            if (!(explicit_direct(b, table, limit) && explicit_direct(b, table, limit) &&
                  explicit_direct(b, table, limit) && explicit_direct(b, table, limit))) break;
        }
        if (b.control < control_end && !explicit_checked(b, table, window)) return false;
    }
    return b.extension == b.extension_end && b.literal == b.literal_end && b.out == b.end;
}

inline bool explicit_decode(const uint8_t* input, size_t size, uint8_t* output, size_t length) {
    if (size < dense1::header || std::memcmp(input, explicit_magic, sizeof(explicit_magic)) ||
        dense1::read<uint64_t>(input + 8) != length) return false;
    const unsigned window = dense1::read<uint32_t>(input + 16), frames = dense1::read<uint32_t>(input + 20);
    if (window != (1u << 20) && window != (4u << 20) && window != (16u << 20)) return false;
    std::array<uint16_t, 256> table{};
    for (unsigned i = 0; i < dense1::escape; ++i) table[i] = lengths(dense1::read<uint16_t>(input + 24 + 2 * i));
    size_t position = dense1::header, written = 0;
    for (unsigned frame = 0; frame < frames; ++frame) {
        if (size - position < explicit_header) return false;
        const auto* header = input + position;
        const unsigned decoded = dense1::read<uint32_t>(header), commands = dense1::read<uint32_t>(header + 4);
        const unsigned escapes = dense1::read<uint32_t>(header + 8), literals = dense1::read<uint32_t>(header + 12);
        position += explicit_header;
        const size_t wire = size_t(commands) + escapes + literals + dense3::literal_pad;
        if (!decoded || decoded > dense1::max_frame || decoded > length - written || wire > size - position ||
            (commands & 3) || (escapes & 1)) return false;
        const auto* control = input + position;
        const auto* extension = control + commands;
        const auto* literal = extension + escapes;
        auto* out = output + written;
        if (!explicit_block({control, extension, literal, out, literal, literal + literals, out, out + decoded},
                            extension, table.data(), window)) return false;
        position += wire;
        written += decoded;
    }
    return position == size && written == length;
}

} // namespace dense4
