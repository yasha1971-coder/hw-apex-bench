#pragma once

#include "ax_fast.h"
#include <array>
#include <algorithm>
#include <utility>

// A lane owns one block's token, extension, literal and output cursors.
struct Lane {
    const uint8_t *token, *token_end, *extension, *extension_end, *literal, *literal_end;
    uint8_t *out, *out_begin, *out_end, *wide_limit;
    uint32_t tail, wide_tokens;

    bool open(const axf_arc_t& a, uint32_t block, uint8_t* destination) {
        const uint64_t begin = axf_boff(&a, block);
        const uint64_t size = axf_boff(&a, block + 1) - begin;
        const uint8_t* source = a.data + begin;
        const uint32_t tokens = axf_rd32(source);
        const uint32_t extensions = axf_rd32(source + 4);
        if (AXF_BHDR + 4ull * tokens + extensions + AXF_PAD > size) return false;
        tail = axf_rd32(source + 8);
        token = source + AXF_BHDR;
        token_end = extension = token + 4ull * tokens;
        extension_end = literal = extension + extensions;
        literal_end = source + size - AXF_PAD;
        const uint32_t length = axf_block_len(&a, block);
        out = out_begin = destination + uint64_t(block) * a.bs;
        out_end = out + length;
        wide_limit = length >= AXF_ROOM ? out_end - (AXF_ROOM - 1) : out;
        wide_tokens = 0;
        return true;
    }

    __attribute__((noinline)) bool exact(uint32_t ll, uint32_t match_code, uint32_t distance, uint32_t mm) {
        int bad = 0;
        if (ll == 63) ll += axf_ext(&extension, extension_end, &bad);
        if (bad || literal > literal_end || size_t(literal_end - literal) < ll || size_t(out_end - out) < ll) return false;
        if (size_t(out_end - out) >= size_t(ll) + 32) axf_cpw(out, literal, ll);
        else memcpy(out, literal, ll);
        out += ll;
        literal += ll;
        if (size_t(out - out_begin) < distance) return false;
        const uint32_t match = match_code == 63 ? AXF_COPY + 1 + axf_ext(&extension, extension_end, &bad) : match_code + mm;
        if (bad || size_t(out_end - out) < match) return false;
        if (size_t(out_end - out) >= size_t(match) + 32) axf_cpw(out, out - distance, match);
        else {
            for (uint32_t offset = 0; offset < match;) {
                const uint32_t length = std::min(match - offset, distance);
                memcpy(out + offset, out + offset - distance, length);
                offset += length;
            }
        }
        out += match;
        return true;
    }

    template<uint32_t MM>
    __attribute__((always_inline)) inline bool step() {
        const uint32_t command = axf_rd32(token);
        token += 4;
        const uint32_t ll = command & 63;
        const uint32_t mc = (command >> 6) & 63;
        const uint32_t distance = (command >> 12) + AXF_MIN_DIST;
        const uint32_t match = mc + MM;
        if constexpr (MM == 16) {
            if (AXF_UNLIKELY(out >= wide_limit || ll == 63 || mc == 63)) return exact(ll, mc, distance, MM);
            axf_cp16(out, literal);
            axf_cp32(out + 16, literal + 16);
            if (ll > 48) axf_cp16(out + 48, literal + 48);
            out += ll;
            literal += ll;
            if (AXF_UNLIKELY(size_t(out - out_begin) < distance)) return false;
            const uint8_t* source = out - distance;
            axf_cp32(out, source);
            axf_cp32(out + 32, source + 32);
            if (match > 64) axf_cp32(out + 64, source + 64);
            out += match;
            return literal <= literal_end;
        } else {
            if (AXF_UNLIKELY(wide_tokens == 0)) {
                if (literal > literal_end) return false;
                wide_tokens = std::min(size_t(out_end - out) / AXF_ROOM, size_t(literal_end - literal) / 62 + 1);
            }
            if (AXF_UNLIKELY(wide_tokens == 0 || ll == 63 || mc == 63)) {
                wide_tokens = 0;
                return exact(ll, mc, distance, MM);
            }
            --wide_tokens;
            axf_cp32(out, literal);
            if (ll > 32) axf_cp32(out + 32, literal + 32);
            out += ll;
            literal += ll;
            if (AXF_UNLIKELY(size_t(out - out_begin) < distance)) return false;
            axf_cpw(out, out - distance, match);
            out += match;
            return true;
        }
    }

    bool finish() const {
        if (literal > literal_end || size_t(literal_end - literal) != tail || size_t(out_end - out) != tail) return false;
        memcpy(out, literal, tail);
        return true;
    }
};

template<uint32_t MM, size_t K, size_t... I>
bool decode_lanes(std::array<Lane, K>& lanes, std::index_sequence<I...>) {
    const auto common = std::min({((lanes[I].token_end - lanes[I].token) / 4)...});
    for (ptrdiff_t i = 0; i < common; ++i) {
        if (AXF_UNLIKELY(!(lanes[I].template step<MM>() && ...))) return false;
    }
    for (auto& lane : lanes) {
        while (lane.token != lane.token_end) {
            if (!lane.template step<MM>()) return false;
        }
        if (!lane.finish()) return false;
    }
    return true;
}

template<uint32_t MM, size_t K>
bool interleave_blocks(const axf_arc_t& archive, uint8_t* output) {
    uint32_t block = 0;
    for (; archive.nb - block >= K; block += K) {
        std::array<Lane, K> lanes;
        for (size_t i = 0; i < K; ++i) {
            if (!lanes[i].open(archive, block + i, output)) return false;
        }
        if (!decode_lanes<MM>(lanes, std::make_index_sequence<K>{})) return false;
    }
    for (; block < archive.nb; ++block) {
        if (!axf_dec_block_of(&archive, block, output + uint64_t(block) * archive.bs)) return false;
    }
    return true;
}

template<size_t K>
bool interleave(const uint8_t* input, size_t size, uint8_t* output, size_t expected) {
    axf_arc_t archive;
    if (axf_open(input, size, &archive) != 0 || archive.orig != expected) return false;
    if (archive.mm == 16) return interleave_blocks<16, K>(archive, output);
    if (archive.mm == 8) return interleave_blocks<8, K>(archive, output);
    return false;
}
