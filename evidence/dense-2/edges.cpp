#include "decoder.h"

#define main dense1_encoder_main
#include "encode.cpp"
#undef main

namespace {

void confirm(const Bytes& raw, const Bytes& archive) {
    Bytes guarded(raw.size() + 128, 0xca);
    auto* out = guarded.data() + 64;
    require(dense2::decode(archive.data(), archive.size(), out, raw.size()), "table decoder rejected fixture");
    require(std::equal(raw.begin(), raw.end(), out), "table decoder output mismatch");
    require(std::all_of(guarded.begin(), guarded.begin() + 64, [](uint8_t c) { return c == 0xca; }) &&
            std::all_of(guarded.end() - 64, guarded.end(), [](uint8_t c) { return c == 0xca; }), "output canary");
    for (size_t cut : {size_t(0), size_t(dense1::header - 1), archive.size() - 1}) {
        require(!dense2::decode(archive.data(), cut, out, raw.size()), "truncation accepted");
    }
}

void first_repeat() {
    constexpr unsigned window = 1u << 20;
    const Bytes raw(1024, 0x41);
    Plan fixture{static_cast<unsigned>(raw.size()), {{0, 15, 0}, {0, 15, 0}, {32, 2, 32}}};
    for (unsigned i = 64; i < raw.size(); i += 32) fixture.tokens.push_back({32, 0, 32});
    auto archive = pack(raw, {fixture}, window).bytes;
    confirm(raw, archive);
    const uint16_t original = dense1::descriptor(2, 32, 1);
    const uint16_t corrupt = dense1::descriptor(2, 32, 0);
    for (unsigned code = 0; code < dense1::escape; ++code) {
        auto* address = archive.data() + 24 + 2 * code;
        if (dense1::read<uint16_t>(address) == original) {
            std::memcpy(address, &corrupt, sizeof(corrupt));
            Bytes output(raw.size());
            require(!dense2::decode(archive.data(), archive.size(), output.data(), output.size()),
                    "repeat before the first explicit distance accepted");
            return;
        }
    }
    throw std::runtime_error("missing corruptible descriptor");
}

void invalid_short_distance() {
    constexpr unsigned window = 1u << 20;
    Plan fixture{60 + 32 * (15 + 32), {}};
    const Bytes raw(fixture.size, 0x41);
    for (unsigned i = 0; i < 4; ++i) fixture.tokens.push_back({0, 15, 0});
    for (unsigned i = 0; i < 32; ++i) fixture.tokens.push_back({64 + i % 2, 15, 32});
    auto archive = pack(raw, {fixture}, window).bytes;
    confirm(raw, archive);
    const auto commands = dense1::read<uint32_t>(archive.data() + dense1::header + 4);
    archive[dense1::header + dense1::frame_header + commands] = 255;
    Bytes output(raw.size());
    require(!dense2::decode(archive.data(), archive.size(), output.data(), output.size()),
            "short-path source before frame accepted");
}

} // namespace

int main() {
    for (unsigned size : {0, 1, 15, 16, 31, 32, 33, 63, 64, 65, 191, 192, 193, 257, 1057, 8192}) {
        Bytes raw(size);
        for (unsigned i = 0; i < size; ++i) raw[i] = (i * 13 + i % 32) & 255;
        confirm(raw, encode(raw, 1u << 20, 1).bytes);
    }
    for (unsigned window : {1u << 20, 4u << 20, 16u << 20}) {
        Bytes raw(window + 96, 0x41);
        Plan fixture{static_cast<unsigned>(raw.size()), {}};
        for (unsigned p = 0; p < window;) {
            const unsigned n = std::min(15u, window - p);
            fixture.tokens.push_back({0, static_cast<uint8_t>(n), 0});
            p += n;
        }
        fixture.tokens.push_back({window, 0, 32});
        fixture.tokens.push_back({window, 0, 64});
        confirm(raw, pack(raw, {fixture}, window).bytes);
    }
    first_repeat();
    invalid_short_distance();
    std::cout << "16 lengths, three inclusive windows, first repeat, invalid short distance, truncations and canaries: PASS\n";
}
