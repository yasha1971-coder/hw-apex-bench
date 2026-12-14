// Independent BF16 byte-split frames, one compression thread and one decoding thread.
#include "aceapex.h"
#include <zstd.h>

#include <algorithm>
#include <array>
#include <charconv>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <memory>
#include <string>
#include <string_view>
#include <vector>

namespace {

constexpr size_t index_bytes = 40;

template <typename Integer>
bool parse_integer(std::string_view text, Integer& result) {
    const auto conversion = std::from_chars(text.data(), text.data() + text.size(), result);
    return conversion.ec == std::errc{} && conversion.ptr == text.data() + text.size();
}

std::vector<unsigned char> read_input(const char* path) {
    std::ifstream input(path, std::ios::binary | std::ios::ate);
    const auto size = input.tellg();
    if (size <= 0) {
        return {};
    }
    input.seekg(0);
    std::vector<unsigned char> bytes(static_cast<size_t>(size));
    if (!input.read(reinterpret_cast<char*>(bytes.data()), size)) {
        return {};
    }
    return bytes;
}

double now() {
    return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

}  // namespace

int main(int argc, char** argv) {
    size_t frame_bytes = 0;
    if (argc < 3 || !parse_integer(argv[2], frame_bytes) || frame_bytes == 0 || frame_bytes % 2) {
        std::fprintf(stderr, "Usage: kvcpu INPUT EVEN_FRAME_BYTES [zstd-LEVEL|aceapex-13 ...]\n");
        return 2;
    }
    const auto raw = read_input(argv[1]);
    const size_t size = raw.size();
    if (!size || size % frame_bytes) {
        std::fprintf(stderr, "Input must contain at least one complete frame\n");
        return 2;
    }
    const size_t frames = size / frame_bytes;
    std::vector<unsigned char> split(size);
    for (size_t frame = 0; frame < frames; ++frame) {
        const auto* original = raw.data() + frame * frame_bytes;
        auto* reordered = split.data() + frame * frame_bytes;
        for (size_t byte = 0; byte < frame_bytes / 2; ++byte) {
            reordered[byte] = original[2 * byte + 1];
            reordered[frame_bytes / 2 + byte] = original[2 * byte];
        }
    }

    std::printf("IN %s n %zu frames %zu zstd %s aceapex %s\n",
                std::filesystem::path(argv[1]).filename().string().c_str(),
                size, frames, ZSTD_versionString(), ACEAPEX_VERSION_STRING);
    std::vector<std::string> codecs;
    if (argc > 3) {
        codecs.assign(argv + 3, argv + argc);
    } else {
        for (int level = 1; level <= 19; ++level) {
            codecs.push_back("zstd-" + std::to_string(level));
        }
        codecs.emplace_back("aceapex-13");
    }

    std::unique_ptr<ZSTD_CCtx, decltype(&ZSTD_freeCCtx)> compression(ZSTD_createCCtx(), ZSTD_freeCCtx);
    std::unique_ptr<ZSTD_DCtx, decltype(&ZSTD_freeDCtx)> decompression(ZSTD_createDCtx(), ZSTD_freeDCtx);
    if (!compression || !decompression) {
        std::fprintf(stderr, "Cannot create zstd contexts\n");
        return 1;
    }

    for (const std::string& codec : codecs) {
        const bool aceapex = codec == "aceapex-13";
        int level = 13;
        if (!aceapex && (codec.rfind("zstd-", 0) != 0 || !parse_integer(std::string_view(codec).substr(5), level)
                        || level < 1 || level > 19)) {
            std::fprintf(stderr, "Unsupported codec or level\n");
            return 2;
        }
        std::vector<std::vector<unsigned char>> packed(frames);
        size_t packed_bytes = 0;
        double start = now();
        for (size_t frame = 0; frame < frames; ++frame) {
            const auto* input = split.data() + frame * frame_bytes;
            auto& output = packed[frame];
            if (aceapex) {
                output.resize(aceapex_compress_bound(frame_bytes));
                const auto result = aceapex_compress(input, frame_bytes, output.data(), output.size(), level, 1);
                if (result <= 0) {
                    std::fprintf(stderr, "ACEAPEX compression failed\n");
                    return 1;
                }
                output.resize(static_cast<size_t>(result));
            } else {
                output.resize(ZSTD_compressBound(frame_bytes));
                const auto result = ZSTD_compressCCtx(compression.get(), output.data(), output.size(),
                                                      input, frame_bytes, level);
                if (ZSTD_isError(result)) {
                    std::fprintf(stderr, "zstd compression failed: %s\n", ZSTD_getErrorName(result));
                    return 1;
                }
                output.resize(result);
            }
            packed_bytes += output.size();
        }
        const double encode_seconds = now() - start;
        std::array<double, 5> decode_seconds{};
        std::vector<unsigned char> output(frame_bytes + 64);
        bool exact = true;
        for (size_t repeat = 0; repeat < decode_seconds.size(); ++repeat) {
            start = now();
            for (size_t frame = 0; frame < frames; ++frame) {
                const auto& archive = packed[frame];
                if (aceapex) {
                    const auto written = aceapex_decompress_mt(archive.data(), archive.size(), output.data(), frame_bytes, 1);
                    exact &= written == static_cast<int64_t>(frame_bytes);
                } else {
                    const auto written = ZSTD_decompressDCtx(decompression.get(), output.data(), frame_bytes,
                                                             archive.data(), archive.size());
                    exact &= written == frame_bytes;
                }
                if (repeat == 0 && std::memcmp(output.data(), split.data() + frame * frame_bytes, frame_bytes)) {
                    exact = false;
                }
            }
            decode_seconds[repeat] = now() - start;
        }
        std::sort(decode_seconds.begin(), decode_seconds.end());
        std::printf("ROW %-10s ratio %.4f c_MBs %.1f d_GBs med %.3f min %.3f max %.3f exact %d\n",
                    codec.c_str(), static_cast<double>(size) / (packed_bytes + index_bytes * frames),
                    size / encode_seconds / 1e6, size / decode_seconds[2] / 1e9,
                    size / decode_seconds.back() / 1e9, size / decode_seconds.front() / 1e9, exact);
        if (!exact) {
            return 1;
        }
    }
    return 0;
}
