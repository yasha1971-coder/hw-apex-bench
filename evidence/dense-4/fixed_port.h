#pragma once

#include "explicit.h"

namespace dense4 {

constexpr unsigned invalid_distance = 1u << 31, repeat_distance = 1u << 24;

inline uint64_t hot_row(dense3::Entry e) {
    if (!e.short_match) return uint64_t(invalid_distance) << 32;
    const unsigned mask = (1u << (8 * e.explicit_distance)) - 1;
    const unsigned shape = e.literals | (unsigned(e.length) << 8) | (unsigned(e.high) << 16) |
                           (e.explicit_distance ? 0 : repeat_distance);
    return (uint64_t(shape) << 32) | mask;
}

struct HotPointers {
    const uint8_t* control;
    const uint8_t* high;
    const uint8_t* literal;
    uint8_t* out;
    unsigned last;
};

[[gnu::always_inline]] inline bool fixed_direct(HotPointers& p, const uint64_t* table, unsigned limit) {
    const unsigned token = dense1::read<uint16_t>(p.control);
    const uint64_t row = table[token & 255];
    const unsigned shape = row >> 32;
    const unsigned packed = (unsigned(dense1::read<uint16_t>(p.high)) << 8) | (token >> 8);
    const unsigned explicit_value = ((packed & unsigned(row)) + dense1::min_distance) | (shape & invalid_distance);
    const unsigned distance = (shape & repeat_distance) ? p.last : explicit_value;
    if (__builtin_expect(distance > limit, false)) return false;

    const unsigned ll = shape & 15;
    const unsigned ml = (shape >> 8) & 127;
    const unsigned high = (shape >> 16) & 3;
    literal16(p.out, p.literal);
    p.out += ll;
    p.literal += ll;
    match32(p.out, p.out - distance);
    p.out += ml;
    p.control += 2;
    p.high += high;
    p.last = distance;
    return true;
}

[[gnu::noinline]] inline void fixed_hot(HotPointers& pins, const uint8_t* stop, const uint64_t* table, unsigned limit) {
    HotPointers p = pins;
    while (p.control < stop) {
        if (!(fixed_direct(p, table, limit) && fixed_direct(p, table, limit) &&
              fixed_direct(p, table, limit) && fixed_direct(p, table, limit))) break;
    }
    pins = p;
}

[[gnu::noinline]] inline bool fixed_block(dense3::Streams s, const dense3::Entry* table,
                                         const uint64_t* hot, unsigned window) {
    while (s.command < s.command_end) {
        const size_t groups = std::min({size_t(s.command_end - s.command) / (2 * tokens_per_group),
            size_t(s.high_end - s.high) / (2 * tokens_per_group), size_t(s.end - s.out) / group_advance,
            size_t(s.literal_end - s.literal) / (literal_width * tokens_per_group)});
        if (groups) {
            HotPointers pins{s.command, s.high, s.literal, s.out, s.last};
            const unsigned limit = std::min(window, static_cast<unsigned>(s.out - s.begin));
            fixed_hot(pins, s.command + 2 * tokens_per_group * groups, hot, limit);
            s.command = pins.control;
            s.high = pins.high;
            s.literal = pins.literal;
            s.out = pins.out;
            s.last = pins.last;
        }
        if (s.command < s.command_end && !dense3::checked(s, table, window)) return false;
    }
    return s.escape == s.escape_end && s.high == s.high_end && s.literal == s.literal_end && s.out == s.end;
}

inline bool fixed_decode(const uint8_t* input, size_t size, uint8_t* output, size_t length) {
    if (size < dense1::header || std::memcmp(input, dense3::magic, sizeof(dense3::magic)) ||
        dense1::read<uint64_t>(input + 8) != length) return false;
    const unsigned window = dense1::read<uint32_t>(input + 16), frames = dense1::read<uint32_t>(input + 20);
    if (window != (1u << 20) && window != (4u << 20) && window != (16u << 20)) return false;
    std::array<dense3::Entry, 256> table{};
    std::array<uint64_t, 256> hot{};
    for (unsigned i = 0; i < dense1::escape; ++i) {
        table[i] = dense3::entry(dense1::read<uint16_t>(input + 24 + 2 * i));
        hot[i] = hot_row(table[i]);
    }
    hot[dense1::escape] = hot_row({});
    size_t position = dense1::header, written = 0;
    for (unsigned frame = 0; frame < frames; ++frame) {
        if (size - position < dense3::frame_header) return false;
        const auto* header = input + position;
        const unsigned decoded = dense1::read<uint32_t>(header), commands = dense1::read<uint32_t>(header + 4);
        const unsigned escapes = dense1::read<uint32_t>(header + 8), suffixes = dense1::read<uint32_t>(header + 12);
        const unsigned literals = dense1::read<uint32_t>(header + 16);
        position += dense3::frame_header;
        const size_t wire = size_t(commands) + escapes + suffixes + literals + dense3::command_pad +
                            dense3::offset_pad + dense3::literal_pad;
        if (!decoded || decoded > dense1::max_frame || decoded > length - written || wire > size - position ||
            ((commands | escapes) & 1)) return false;
        const auto* control = input + position;
        const auto* escape = control + commands + dense3::command_pad;
        const auto* high = escape + escapes;
        const auto* literal = high + suffixes + dense3::offset_pad;
        auto* out = output + written;
        if (!fixed_block({control, control + commands, escape, high, high, high + suffixes, literal, literal + literals,
                          out, out, out + decoded, window + 1}, table.data(), hot.data(), window)) return false;
        position += wire;
        written += decoded;
    }
    return position == size && written == length;
}

} // namespace dense4
