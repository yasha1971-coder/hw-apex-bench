#pragma once

#include <algorithm>
#include <array>
#include <bit>
#include <cstdint>
#include <cstring>
#include <immintrin.h>
#include <vector>

namespace dense1 {

using Bytes = std::vector<uint8_t>;
constexpr char magic[8] = {'D', 'E', 'N', 'S', 'E', '1', '\r', '\n'};
constexpr unsigned min_distance = 32;
constexpr unsigned max_frame = 32u << 20;
constexpr unsigned escape = 255;
constexpr unsigned header = 24 + 2 * escape;
constexpr unsigned frame_header = 16;
constexpr unsigned offset_pad = 4;
constexpr unsigned literal_pad = 16;
static_assert(std::endian::native == std::endian::little);

template<class T> inline T read(const uint8_t* p) {
    T result;
    std::memcpy(&result, p, sizeof(result));
    return result;
}

template<class T> void append(Bytes& bytes, T value) {
    const size_t n = bytes.size();
    bytes.resize(n + sizeof(value));
    std::memcpy(bytes.data() + n, &value, sizeof(value));
}

inline unsigned width(unsigned distance) {
    const unsigned v = distance - min_distance;
    return 1 + (v > 255) + (v > 65535);
}

inline uint16_t descriptor(unsigned literals, unsigned len, unsigned distance_width) {
    return static_cast<uint16_t>(literals | (len << 4) | (distance_width << 11));
}

struct Entry {
    uint32_t mask = 0;
    uint8_t literals = 0, length = 0, bytes = 0;
    bool direct = false;
};

inline Entry entry(uint16_t code) {
    if (code >= (1u << 13)) return {};
    const unsigned literals = code & 15, length = (code >> 4) & 127, bytes = code >> 11;
    if ((length == 0 && (!literals || bytes)) || (length && (length < 4 || length > 64))) return {};
    return {(1u << (8 * bytes)) - 1, static_cast<uint8_t>(literals), static_cast<uint8_t>(length),
            static_cast<uint8_t>(bytes), length >= 4 && length <= 32};
}

struct Frame {
    const uint8_t* command;
    const uint8_t* command_end;
    const uint8_t* offset;
    const uint8_t* offset_end;
    const uint8_t* literal;
    const uint8_t* literal_end;
    uint8_t* out;
    uint8_t* begin;
    uint8_t* out_end;
    unsigned last = 0;
};

inline bool valid_distance(const Frame& f, const Entry& e, unsigned distance, unsigned window) {
    return distance >= min_distance && distance <= window &&
           distance <= static_cast<size_t>(f.out - f.begin) + e.literals;
}

inline bool direct(Frame& f, const Entry* table, unsigned window) {
    const Entry e = table[*f.command];
    if (!e.direct) return false;
    const unsigned wire = read<uint32_t>(f.offset) & e.mask;
    const unsigned distance = e.bytes ? wire + min_distance : f.last;
    if (!valid_distance(f, e, distance, window)) return false;
    _mm_storeu_si128(reinterpret_cast<__m128i*>(f.out),
                     _mm_loadu_si128(reinterpret_cast<const __m128i*>(f.literal)));
    uint8_t* match = f.out + e.literals;
    _mm256_storeu_si256(reinterpret_cast<__m256i*>(match),
                        _mm256_loadu_si256(reinterpret_cast<const __m256i*>(match - distance)));
    ++f.command;
    f.literal += e.literals;
    f.offset += e.bytes;
    f.out = match + e.length;
    f.last = distance;
    return true;
}

inline bool checked(Frame& f, const Entry* table, unsigned window) {
    const unsigned code = *f.command++;
    Entry e = table[code];
    if (code == escape) {
        if (f.command_end - f.command < 2) return false;
        e = entry(read<uint16_t>(f.command));
        f.command += 2;
    }
    if (!(e.literals || e.length) || f.literal_end - f.literal < e.literals ||
            f.offset_end - f.offset < e.bytes || f.out_end - f.out < e.literals + e.length) return false;
    unsigned distance = f.last;
    if (e.bytes) distance = (read<uint32_t>(f.offset) & e.mask) + min_distance;
    if (e.length && !valid_distance(f, e, distance, window)) return false;
    std::memcpy(f.out, f.literal, e.literals);
    f.out += e.literals;
    f.literal += e.literals;
    f.offset += e.bytes;
    if (e.length) {
        for (unsigned remaining = e.length; remaining; ) {
            const unsigned count = std::min(remaining, distance);
            std::memcpy(f.out, f.out - distance, count);
            f.out += count;
            remaining -= count;
        }
        f.last = distance;
    }
    return true;
}

inline bool decode_frame(Frame f, const Entry* table, unsigned window) {
    while (f.command < f.command_end) {
        if (f.command_end - f.command >= 4 && f.offset_end - f.offset >= 12 &&
                f.literal_end - f.literal >= 60 && f.out_end - f.out >= 192 &&
                direct(f, table, window) && direct(f, table, window) &&
                direct(f, table, window) && direct(f, table, window)) continue;
        if (!checked(f, table, window)) return false;
    }
    return f.offset == f.offset_end && f.literal == f.literal_end && f.out == f.out_end;
}

inline bool decode(const uint8_t* input, size_t input_size, uint8_t* output, size_t output_size) {
    if (input_size < header || std::memcmp(input, magic, sizeof(magic)) ||
            read<uint64_t>(input + 8) != output_size) return false;
    const unsigned window = read<uint32_t>(input + 16), frames = read<uint32_t>(input + 20);
    if (window != (1u << 20) && window != (4u << 20) && window != (16u << 20)) return false;
    std::array<Entry, 256> table{};
    for (unsigned i = 0; i < escape; ++i) table[i] = entry(read<uint16_t>(input + 24 + 2 * i));
    size_t pos = header, written = 0;
    for (unsigned i = 0; i < frames; ++i) {
        if (input_size - pos < frame_header) return false;
        const uint8_t* p = input + pos;
        const unsigned size = read<uint32_t>(p), commands = read<uint32_t>(p + 4);
        const unsigned offsets = read<uint32_t>(p + 8), literals = read<uint32_t>(p + 12);
        pos += frame_header;
        const size_t wire = size_t(commands) + offsets + literals + offset_pad + literal_pad;
        if (!size || size > max_frame || size > output_size - written || wire > input_size - pos) return false;
        const uint8_t* cmd = input + pos;
        const uint8_t* off = cmd + commands;
        const uint8_t* lit = off + offsets + offset_pad;
        uint8_t* out = output + written;
        const Frame frame{cmd, off, off, off + offsets, lit, lit + literals, out, out, out + size};
        if (!decode_frame(frame, table.data(), window)) return false;
        pos += wire;
        written += size;
    }
    return pos == input_size && written == output_size;
}
} // namespace dense1
