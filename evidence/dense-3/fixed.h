#pragma once

#include "dense.h"

namespace dense3 {

using dense1::Bytes;
using dense1::read;
constexpr char magic[8] = {'D', 'E', 'N', 'S', 'E', '3', '\r', '\n'};
constexpr unsigned frame_header = 20, command_pad = 4, offset_pad = 4, literal_pad = 16;
constexpr unsigned min_distance = dense1::min_distance;

struct Entry {
    uint16_t high_mask = 0;
    uint8_t literals = 0, length = 0, high = 0, explicit_distance = 0, short_match = 0;
};

inline Entry entry(uint16_t descriptor) {
    const auto original = dense1::entry(descriptor);
    const unsigned high = original.bytes ? original.bytes - 1 : 0;
    return {static_cast<uint16_t>((1u << (8 * high)) - 1), original.literals, original.length,
            static_cast<uint8_t>(high), original.bytes, static_cast<uint8_t>(original.direct)};
}

struct Streams {
    const uint8_t *command, *command_end, *escape, *escape_end, *high, *high_end, *literal, *literal_end;
    uint8_t *out, *begin, *end;
    unsigned last;
};

inline unsigned distance(Streams& streams, Entry e, unsigned low) {
    const unsigned high = read<uint16_t>(streams.high) & e.high_mask;
    const unsigned explicit_value = ((high << 8) | low) + min_distance;
    return e.explicit_distance ? explicit_value : streams.last;
}

inline bool copy_short(Streams& streams, const Entry* table, unsigned limit) {
    const unsigned command = read<uint16_t>(streams.command);
    const Entry e = table[command & 255];
    if (!e.short_match) return false;
    const unsigned match_distance = distance(streams, e, command >> 8);
    if (match_distance > limit) return false;
    uint8_t* match = streams.out + e.literals;
    _mm_storeu_si128(reinterpret_cast<__m128i*>(streams.out),
                     _mm_loadu_si128(reinterpret_cast<const __m128i*>(streams.literal)));
    _mm256_storeu_si256(reinterpret_cast<__m256i*>(match),
                        _mm256_loadu_si256(reinterpret_cast<const __m256i*>(match - match_distance)));
    streams.command += 2;
    streams.high += e.high;
    streams.literal += e.literals;
    streams.out = match + e.length;
    streams.last = match_distance;
    return true;
}

[[gnu::noinline]] inline bool checked(Streams& streams, const Entry* table, unsigned window) {
    const unsigned command = read<uint16_t>(streams.command);
    streams.command += 2;
    Entry e = table[command & 255];
    if ((command & 255) == dense1::escape) {
        if (streams.escape_end - streams.escape < 2) return false;
        e = entry(read<uint16_t>(streams.escape));
        streams.escape += 2;
    }
    if (!(e.literals || e.length) || streams.literal_end - streams.literal < e.literals ||
        streams.high_end - streams.high < e.high || streams.end - streams.out < e.literals + e.length) return false;
    const unsigned match_distance = distance(streams, e, command >> 8);
    if (e.length && (match_distance > window || match_distance > streams.out - streams.begin + e.literals)) return false;
    std::memcpy(streams.out, streams.literal, e.literals);
    streams.out += e.literals;
    streams.literal += e.literals;
    streams.high += e.high;
    if (e.length) {
        for (unsigned length = e.length; length;) {
            const unsigned count = std::min(length, match_distance);
            std::memcpy(streams.out, streams.out - match_distance, count);
            streams.out += count;
            length -= count;
        }
        streams.last = match_distance;
    }
    return true;
}

inline bool decode_frame(Streams streams, const Entry* table, unsigned window) {
    while (streams.command < streams.command_end) {
        const unsigned limit = std::min(window, static_cast<unsigned>(streams.out - streams.begin));
        auto groups = std::min({(streams.command_end - streams.command) / 8,
                                (streams.high_end - streams.high) / 8,
                                (streams.literal_end - streams.literal) / 60,
                                (streams.end - streams.out) / 192});
        while (groups && copy_short(streams, table, limit) && copy_short(streams, table, limit) &&
               copy_short(streams, table, limit) && copy_short(streams, table, limit)) --groups;
        if (streams.command == streams.command_end) break;
        if (!checked(streams, table, window)) return false;
    }
    return streams.escape == streams.escape_end && streams.high == streams.high_end &&
           streams.literal == streams.literal_end && streams.out == streams.end;
}

inline bool decode(const uint8_t* input, size_t input_size, uint8_t* output, size_t output_size) {
    if (input_size < dense1::header || std::memcmp(input, magic, sizeof(magic)) ||
        read<uint64_t>(input + 8) != output_size) return false;
    const unsigned window = read<uint32_t>(input + 16), frames = read<uint32_t>(input + 20);
    if (window != (1u << 20) && window != (4u << 20) && window != (16u << 20)) return false;
    std::array<Entry, 256> table{};
    for (unsigned i = 0; i < dense1::escape; ++i) table[i] = entry(read<uint16_t>(input + 24 + 2 * i));
    size_t consumed = dense1::header, written = 0;
    for (unsigned i = 0; i < frames; ++i) {
        if (input_size - consumed < frame_header) return false;
        const auto* header = input + consumed;
        const auto size = read<uint32_t>(header);
        const auto commands = read<uint32_t>(header + 4);
        const auto escapes = read<uint32_t>(header + 8);
        const auto suffixes = read<uint32_t>(header + 12);
        const auto literals = read<uint32_t>(header + 16);
        consumed += frame_header;
        const size_t wire = size_t(commands) + escapes + suffixes + literals + command_pad + offset_pad + literal_pad;
        if (!size || size > dense1::max_frame || size > output_size - written || wire > input_size - consumed ||
            ((commands | escapes) & 1)) return false;
        const auto* cmd = input + consumed;
        const auto* esc = cmd + commands + command_pad;
        const auto* high = esc + escapes;
        const auto* lit = high + suffixes + offset_pad;
        auto* out = output + written;
        if (!decode_frame({cmd, cmd + commands, esc, esc + escapes, high, high + suffixes,
                           lit, lit + literals, out, out, out + size, window + 1}, table.data(), window)) return false;
        consumed += wire;
        written += size;
    }
    return consumed == input_size && written == output_size;
}

} // namespace dense3
