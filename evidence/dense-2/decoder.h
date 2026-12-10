#pragma once

#include "dense.h"

namespace dense2 {

using dense1::Entry;
using dense1::Frame;
using dense1::read;

inline bool copy_short(Frame& frame, const Entry* table, unsigned window) {
    const Entry entry = table[*frame.command];
    if (!entry.direct) return false;

    // A repeat is initially invalid. Every explicit wire value decodes to at least 32.
    const unsigned explicit_distance = (read<uint32_t>(frame.offset) & entry.mask) + dense1::min_distance;
    const unsigned distance = entry.bytes == 0 ? frame.last : explicit_distance;
    const unsigned prefix = static_cast<unsigned>(frame.out - frame.begin) + entry.literals;
    if (distance > std::min(window, prefix)) return false;

    auto* match = frame.out + entry.literals;
    const auto literals = _mm_loadu_si128(reinterpret_cast<const __m128i*>(frame.literal));
    _mm_storeu_si128(reinterpret_cast<__m128i*>(frame.out), literals);
    const auto bytes = _mm256_loadu_si256(reinterpret_cast<const __m256i*>(match - distance));
    _mm256_storeu_si256(reinterpret_cast<__m256i*>(match), bytes);

    ++frame.command;
    frame.offset += entry.bytes;
    frame.literal += entry.literals;
    frame.out = match + entry.length;
    frame.last = distance;
    return true;
}

[[gnu::noinline]] inline bool decode_checked(Frame& frame, const Entry* table, unsigned window) {
    if (frame.last > window) frame.last = 0;
    if (!dense1::checked(frame, table, window)) return false;
    if (!frame.last) frame.last = window + 1;
    return true;
}

inline bool decode_frame(Frame frame, const Entry* table, unsigned window) {
    frame.last = window + 1;
    while (frame.command < frame.command_end) {
        // A fast command consumes at most three offset bytes and 15 literal bytes.
        // The 16B/32B copies can write past their logical end within this envelope.
        const auto input_budget = std::min({frame.command_end - frame.command,
                                           (frame.offset_end - frame.offset) / 3,
                                           (frame.literal_end - frame.literal) / 15});
        const auto groups = std::min(input_budget, (frame.out_end - frame.out) / 48) / 4;
        auto remaining = groups;
        while (remaining && copy_short(frame, table, window) && copy_short(frame, table, window) &&
               copy_short(frame, table, window) && copy_short(frame, table, window)) --remaining;
        if (frame.command == frame.command_end) break;
        if (!decode_checked(frame, table, window)) return false;
    }
    return frame.offset == frame.offset_end && frame.literal == frame.literal_end && frame.out == frame.out_end;
}

inline bool decode(const uint8_t* input, size_t input_size, uint8_t* output, size_t output_size) {
    if (input_size < dense1::header || std::memcmp(input, dense1::magic, sizeof(dense1::magic)) ||
        read<uint64_t>(input + 8) != output_size) return false;
    const unsigned window = read<uint32_t>(input + 16);
    if (window != (1u << 20) && window != (4u << 20) && window != (16u << 20)) return false;
    const unsigned frames = read<uint32_t>(input + 20);
    std::array<Entry, 256> table{};
    for (unsigned i = 0; i < dense1::escape; ++i) table[i] = dense1::entry(read<uint16_t>(input + 24 + 2 * i));

    size_t consumed = dense1::header, written = 0;
    for (unsigned i = 0; i < frames; ++i) {
        if (input_size - consumed < dense1::frame_header) return false;
        const uint8_t* header = input + consumed;
        const auto size = read<uint32_t>(header);
        const auto commands = read<uint32_t>(header + 4);
        const auto offsets = read<uint32_t>(header + 8);
        const auto literals = read<uint32_t>(header + 12);
        consumed += dense1::frame_header;
        const size_t wire = size_t(commands) + offsets + literals + dense1::offset_pad + dense1::literal_pad;
        if (!size || size > dense1::max_frame || size > output_size - written || wire > input_size - consumed) {
            return false;
        }
        const auto* command = input + consumed;
        const auto* offset = command + commands;
        const auto* literal = offset + offsets + dense1::offset_pad;
        auto* out = output + written;
        if (!dense2::decode_frame({command, offset, offset, offset + offsets, literal, literal + literals,
                                  out, out, out + size}, table.data(), window)) return false;
        consumed += wire;
        written += size;
    }
    return consumed == input_size && written == output_size;
}

} // namespace dense2
