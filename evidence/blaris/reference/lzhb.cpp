#include "resident_context.h"
#include "binencdec.hpp"

#include <bit>
#include <cstring>
#include <memory>
#include <span>

namespace {

struct State {
    std::vector<lzhb::PhrasePos> index;
    std::span<const std::uint8_t> positions, sources;
    std::uint32_t pos_width, src_width;
    std::uint32_t size;
};

constexpr std::size_t HeaderBytes = 12;

std::uint32_t little_u32(std::span<const std::uint8_t> bytes) {
    return std::uint32_t(bytes[0]) | std::uint32_t(bytes[1]) << 8 |
           std::uint32_t(bytes[2]) << 16 | std::uint32_t(bytes[3]) << 24;
}

std::uint32_t read_field(std::span<const std::uint8_t> table, std::size_t index, unsigned width) {
    std::size_t bit = index * width;
    std::uint32_t value = 0;
    for (unsigned end = 0; end < width; ++end, ++bit)
        value = (value << 1) | ((table[bit / 8] >> (7 - bit % 8)) & 1u);
    return value;
}

} // namespace

unsigned hc_abi() { return 2; }
const char* hc_version() { return LZHB_VERSION; }
std::uint64_t hc_size(void* ctx) { return static_cast<State*>(ctx)->size; }
void hc_close(void* ctx) { delete static_cast<State*>(ctx); }

void* hc_open(const void* archive, std::size_t bytes, const char* sidecar, std::uint64_t expected) {
    if (std::endian::native != std::endian::little || !archive || bytes < HeaderBytes ||
            (sidecar && *sidecar)) return nullptr;
    const std::span data(static_cast<const std::uint8_t*>(archive), bytes);
    const auto count = little_u32(data.first(4));
    const auto pos_width = little_u32(data.subspan(4, 4));
    const auto src_width = little_u32(data.subspan(8, 4));
    if (!count || !pos_width || pos_width > 31 || !src_width || src_width > 31) return nullptr;
    const auto pos_bits = std::uint64_t(count) * pos_width;
    const auto src_bits = std::uint64_t(count) * src_width;
    // The pinned CLI computes table bit lengths in unsigned 32-bit arithmetic.
    if (pos_bits > UINT32_MAX || src_bits > UINT32_MAX) return nullptr;
    const auto pos_bytes = std::size_t((pos_bits + 7) / 8);
    const auto src_bytes = std::size_t((src_bits + 7) / 8);
    if (pos_bytes + src_bytes != bytes - HeaderBytes) return nullptr;
    const auto positions = data.subspan(HeaderBytes, pos_bytes);
    const auto sources = data.subspan(HeaderBytes + pos_bytes, src_bytes);
    try {
        auto state = std::make_unique<State>();
        state->positions = positions;
        state->sources = sources;
        state->pos_width = pos_width;
        state->src_width = src_width;
        state->index.reserve(count);
        std::uint32_t previous = 0;
        for (std::size_t i = 0; i < count; ++i) {
            const auto end = read_field(positions, i, pos_width);
            const auto source = read_field(sources, i, src_width);
            if (end <= previous || (end - previous == 1 ? source > 255 : source >= previous)) return nullptr;
            state->index.push_back({.pos = end, .src = source});
            previous = end;
        }
        if (expected != UINT64_MAX && previous != expected) return nullptr;
        state->size = previous;
        return state.release();
    } catch (const std::exception&) {
        return nullptr;
    }
}

std::int64_t hc_region(void* ctx, std::uint64_t offset, void* dst, std::size_t length) {
    const auto& state = *static_cast<State*>(ctx);
    if (!hc_bounds(state.size, offset, length) || (!dst && length)) return -1;
    auto* out = static_cast<char*>(dst);
    for (std::size_t i = 0; i < length; ++i)
        out[i] = lzhb::access(state.index, static_cast<uInt>(offset + i));
    return static_cast<std::int64_t>(length);
}

std::int64_t hc_decode(void* ctx, void* dst, std::size_t capacity) {
    const auto& state = *static_cast<State*>(ctx);
    if (!dst || capacity < state.size) return -1;
    try {
        // The stock file decoder unpacks these same two position-coded tables.
        std::vector<lzhb::Phrase> phrases;
        phrases.reserve(state.index.size());
        std::uint32_t previous = 0;
        for (std::size_t i = 0; i < state.index.size(); ++i) {
            const auto end = read_field(state.positions, i, state.pos_width);
            const auto source = read_field(state.sources, i, state.src_width);
            phrases.push_back({.len = end - previous, .src = source});
            previous = end;
        }
        const auto output = lzhb::decode(phrases);
        if (output.size() != state.size) return -1;
        std::memcpy(dst, output.data(), output.size());
        return state.size;
    } catch (const std::exception&) {
        return -1;
    }
}
