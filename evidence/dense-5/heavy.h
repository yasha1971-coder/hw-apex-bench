#pragma once

#include <algorithm>
#include <array>
#include <bit>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <immintrin.h>
#include <limits>

namespace heavy_probe {

static_assert(std::endian::native == std::endian::little);
constexpr unsigned minimum_distance = 33, maximum_distance = (1u << 24) + 32;
constexpr unsigned literal_suffix = 32, small_limit = 32;
constexpr unsigned repeat_flag = 1u << 16, short_flag = 1u << 17;

struct Entry {
    uint32_t length;
    uint16_t literals;
    uint8_t offset_width;
    bool repeat;
};

constexpr Entry entry(char kind, uint16_t literals, uint32_t length) {
    return {length, literals, uint8_t(kind == 'S' ? 1 : kind == 'N' ? 2 : kind == 'F' ? 3 : 0), kind == 'R'};
}

#include "heavy-tables.inc"

template<class T> inline T load(const uint8_t* pointer) {
    T value;
    std::memcpy(&value, pointer, sizeof(value));
    return value;
}

inline unsigned u24(const uint8_t* p) { return unsigned(p[0]) | (unsigned(p[1]) << 8) | (unsigned(p[2]) << 16); }

inline void bytes16(uint8_t* out, const uint8_t* in) {
    _mm_storeu_si128(reinterpret_cast<__m128i*>(out), _mm_loadu_si128(reinterpret_cast<const __m128i*>(in)));
}

inline void bytes32(uint8_t* out, const uint8_t* in) {
    _mm256_storeu_si256(reinterpret_cast<__m256i*>(out), _mm256_loadu_si256(reinterpret_cast<const __m256i*>(in)));
}

constexpr auto direct_table(const std::array<Entry, 256>& source) {
    std::array<uint64_t, 256> table{};
    for (size_t i = 0; i < source.size(); ++i) {
        const auto e = source[i];
        if (e.literals > 16 || !e.length || e.length > 32) continue;
        const unsigned mask = (1u << (8 * e.offset_width)) - 1;
        const unsigned shape = e.literals | (unsigned(e.literals + e.length) << 8) |
                               (e.repeat ? repeat_flag : 0) | short_flag | (unsigned(e.offset_width) << 24);
        table[i] = (uint64_t(shape) << 32) | mask;
    }
    return table;
}

inline constexpr auto direct_a = direct_table(book_a), direct_s = direct_table(book_s);

struct Cursor {
    const uint8_t *cmd, *off, *lit;
    uint8_t* output;
    unsigned previous;
};

template<bool CheckHistory>
[[gnu::always_inline]] inline bool direct(Cursor& cursor, const uint64_t* table, size_t history) {
    const uint64_t packed = table[*cursor.cmd];
    const unsigned shape = packed >> 32;
    if (!(shape & short_flag)) return false;
    const unsigned wire = (load<uint32_t>(cursor.off) & unsigned(packed)) + minimum_distance;
    const unsigned distance = (shape & repeat_flag) ? cursor.previous : wire;
    if constexpr (CheckHistory) {
        if (distance > history) return false;
    }
    const unsigned literals = shape & 255;
    const unsigned produced = (shape >> 8) & 255;
    auto* match = cursor.output + literals;
    bytes16(cursor.output, cursor.lit);
    bytes32(match, match - distance);
    cursor.cmd++;
    cursor.off += shape >> 24;
    cursor.lit += literals;
    cursor.output += produced;
    cursor.previous = distance;
    return true;
}

template<bool CheckHistory>
[[gnu::noinline]] inline void groups(Cursor& state, const uint8_t* stop, const uint64_t* table, size_t history) {
    Cursor cursor = state;
    while (cursor.cmd < stop) {
        if (!direct<CheckHistory>(cursor, table, history) || !direct<CheckHistory>(cursor, table, history) ||
            !direct<CheckHistory>(cursor, table, history) || !direct<CheckHistory>(cursor, table, history)) break;
    }
    state = cursor;
}

[[gnu::noinline]] inline bool exact(Cursor& p, Entry e, const uint8_t* off_end, const uint8_t* lit_end,
                                   uint8_t* begin, const uint8_t* body_end) {
    if (off_end - p.off < e.offset_width || lit_end - p.lit < e.literals ||
        body_end - p.output < unsigned(e.literals + e.length)) return false;
    const auto* off = p.off;
    unsigned code = 0;
    for (unsigned i = 0; i < e.offset_width; ++i) code |= unsigned(off[i]) << (8 * i);
    const unsigned distance = e.offset_width ? code + minimum_distance : p.previous;
    if (e.length && distance > size_t(p.output - begin) + e.literals) return false;
    std::memcpy(p.output, p.lit, e.literals);
    p.output += e.literals;
    p.lit += e.literals;
    if (e.length) {
        unsigned remaining = e.length;
        while (remaining >= 32) {
            bytes32(p.output, p.output - distance);
            p.output += 32;
            remaining -= 32;
        }
        std::memcpy(p.output, p.output - distance, remaining);
        p.output += remaining;
        p.previous = distance;
    }
    p.off += e.offset_width;
    ++p.cmd;
    return true;
}

[[gnu::noinline]] inline bool decode_block(Cursor& p, const Entry* table, const uint64_t* hot,
                                           const uint8_t* cmd_end, const uint8_t* off_end, const uint8_t* lit_end,
                                           uint8_t* begin, const uint8_t* overall_end) {
    const auto* body_end = overall_end - literal_suffix;
    while (p.cmd < cmd_end) {
        if (p.output > body_end) return false;
        const auto count = std::min({(cmd_end - p.cmd) / 4, (off_end - p.off) / 12,
                                    (lit_end - p.lit) / 64, (body_end - p.output) / 192});
        const auto* stop = p.cmd + count * 4;
        const auto history = size_t(p.output - begin);
        if (history >= maximum_distance && p.previous <= maximum_distance) groups<false>(p, stop, hot, 0);
        else groups<true>(p, stop, hot, history);
        if (p.cmd == cmd_end) break;
        if (!exact(p, table[*p.cmd], off_end, lit_end, begin, body_end)) return false;
    }
    const auto tail = lit_end - p.lit;
    if (p.off != off_end || overall_end - p.output < tail) return false;
    std::memcpy(p.output, p.lit, tail);
    p.output += tail;
    return true;
}

inline bool decode(const uint8_t* archive, size_t size, uint8_t* output, size_t length) {
    if (size < 8) return false;
    const uint64_t header = load<uint64_t>(archive);
    const unsigned flags = header >> 56;
    if ((flags != 1 && flags != 5) || (header & ((1ull << 56) - 1)) != length) return false;
    if (length <= small_limit) {
        if (size != 8 + length) return false;
        if (length) std::memcpy(output, archive + 8, length);
        return true;
    }
    const auto& table = flags == 1 ? book_a : book_s;
    const auto& hot = flags == 1 ? direct_a : direct_s;
    auto* out_end = output + length;
    auto* write = output;
    const auto* next = archive + 8;
    const auto* end = archive + size;
    unsigned previous = std::numeric_limits<unsigned>::max();
    while (next < end) {
        if (end - next < 9) return false;
        const unsigned commands = u24(next), offsets = u24(next + 3), literals = u24(next + 6);
        next += 9;
        if (size_t(end - next) < size_t(commands) + offsets + literals) return false;
        const auto* cmd_end = next + commands;
        const auto* off_end = cmd_end + offsets;
        const auto* lit_end = off_end + literals;
        Cursor cursor{next, cmd_end, off_end, write, previous};
        if (!decode_block(cursor, table.data(), hot.data(), cmd_end, off_end, lit_end, output, out_end)) return false;
        write = cursor.output;
        previous = cursor.previous;
        next = lit_end;
    }
    return write == out_end;
}

} // namespace heavy_probe
