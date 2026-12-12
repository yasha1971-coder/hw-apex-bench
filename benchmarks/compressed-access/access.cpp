#include "aceapex.h"
#include "htslib/bgzf.h"
#include "zstd_seekable.h"

#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <functional>
#include <iostream>
#include <memory>
#include <random>
#include <stdexcept>
#include <vector>

extern "C" {
struct aceapex_dec;
aceapex_dec* aceapex_dec_open(const void*, size_t);
int64_t aceapex_dec_region(aceapex_dec*, void*, size_t, uint64_t, uint64_t);
void aceapex_dec_close(aceapex_dec*);
}

using Bytes = std::vector<char>;
using Clock = std::chrono::steady_clock;
constexpr size_t window = 4096;
constexpr size_t frame = 65536;

static void require(bool ok, const char* error) {
    if (!ok) throw std::runtime_error(error);
}

static Bytes load(const char* path) {
    std::ifstream in(path, std::ios::binary | std::ios::ate);
    require(bool(in), path);
    const auto size = in.tellg();
    require(size >= 0, "input size");
    Bytes result(static_cast<size_t>(size));
    in.seekg(0);
    require(bool(in.read(result.data(), size)), path);
    return result;
}

static void output(const Bytes& data, size_t size) {
    std::cout.write(data.data(), size);
    require(bool(std::cout), "archive or output write failed");
}

static void ace_encode(const Bytes& raw) {
    Bytes archive(aceapex_compress_bound(raw.size()));
    const auto size = aceapex_compress(raw.data(), raw.size(), archive.data(), archive.size(), 3, 1);
    require(size > 0, "ACEAPEX encode");
    output(archive, size);
}

static void zstd_encode(const Bytes& raw, unsigned granularity = frame) {
    std::unique_ptr<ZSTD_seekable_CStream, decltype(&ZSTD_seekable_freeCStream)>
        cs(ZSTD_seekable_createCStream(), ZSTD_seekable_freeCStream);
    require(cs && !ZSTD_isError(ZSTD_seekable_initCStream(cs.get(), 3, 1, granularity)), "seekable encoder");
    Bytes buffer(ZSTD_CStreamOutSize());
    ZSTD_inBuffer in{raw.data(), raw.size(), 0};
    while (in.pos < in.size) {
        ZSTD_outBuffer out{buffer.data(), buffer.size(), 0};
        require(!ZSTD_isError(ZSTD_seekable_compressStream(cs.get(), &out, &in)), "seekable encode");
        output(buffer, out.pos);
    }
    for (;;) {
        ZSTD_outBuffer out{buffer.data(), buffer.size(), 0};
        const size_t left = ZSTD_seekable_endStream(cs.get(), &out);
        require(!ZSTD_isError(left), "seekable end stream");
        output(buffer, out.pos);
        if (left == 0) break;
    }
}

static std::vector<size_t> region_offsets(size_t size) {
    require(size >= 2 * frame, "region input too small");
    std::mt19937_64 rng(702);
    std::vector<size_t> offsets{0, frame - 2, size - window};
    while (offsets.size() < 256) offsets.push_back(rng() % (size - window + 1));
    return offsets;
}

static void region(const std::string& codec, const Bytes& raw, const char* path, bool timed) {
    const auto offsets = region_offsets(raw.size());
    const auto archive = codec == "bgzf" ? Bytes{} : load(path);
    std::unique_ptr<aceapex_dec, decltype(&aceapex_dec_close)> ace(nullptr, aceapex_dec_close);
    std::unique_ptr<ZSTD_seekable, decltype(&ZSTD_seekable_free)> seek(nullptr, ZSTD_seekable_free);
    std::unique_ptr<BGZF, decltype(&bgzf_close)> bgzf(nullptr, bgzf_close);
    std::function<bool(char*, size_t)> read;
    if (codec == "aceapex") {
        ace.reset(aceapex_dec_open(archive.data(), archive.size()));
        require(bool(ace), "ACEAPEX open");
        read = [&](char* dst, size_t offset) {
            return aceapex_dec_region(ace.get(), dst, window, offset, window) == window;
        };
    } else if (codec == "zstd") {
        seek.reset(ZSTD_seekable_create());
        require(seek && !ZSTD_isError(ZSTD_seekable_initBuff(seek.get(), archive.data(), archive.size())), "seekable open");
        read = [&](char* dst, size_t offset) {
            return ZSTD_seekable_decompress(seek.get(), dst, window, offset) == window;
        };
    } else {
        require(codec == "bgzf", "unknown region codec");
        bgzf.reset(bgzf_open(path, "r"));
        const std::string sidecar = std::string(path) + ".gzi";
        require(bgzf && bgzf_index_load(bgzf.get(), sidecar.c_str(), nullptr) == 0, "BGZF open/index");
        read = [&](char* dst, size_t offset) {
            return bgzf_useek(bgzf.get(), offset, SEEK_SET) == 0 && bgzf_read(bgzf.get(), dst, window) == window;
        };
    }

    std::array<char, window> buffer{};
    auto batch = [&](bool measure) {
        std::vector<double> ns;
        for (const auto offset : offsets) {
            const auto begin = Clock::now();
            const bool ok = read(buffer.data(), offset);
            const auto end = Clock::now();
            require(ok && std::memcmp(raw.data() + offset, buffer.data(), window) == 0, "region output differs");
            if (measure) ns.push_back(std::chrono::duration<double, std::nano>(end - begin).count());
        }
        std::sort(ns.begin(), ns.end());
        return ns;
    };
    batch(false);
    if (!timed) {
        for (size_t offset = 0; offset + window <= raw.size(); offset += window) {
            require(read(buffer.data(), offset) && std::memcmp(raw.data() + offset, buffer.data(), window) == 0,
                    "region round trip differs");
        }
        return;
    }
    const auto until = Clock::now() + std::chrono::milliseconds(250);
    while (Clock::now() < until) batch(false);
    for (int round = 0; round < 5; ++round) {
        for (double value : batch(true)) std::cout << value << ' ';
        std::cout << '\n';
    }
}

int main(int argc, char** argv) {
    try {
        require(argc >= 3, "usage: access encode-ace|encode-zstd RAW; decode-ace ARCHIVE SIZE THREADS; region RAW CODEC ARCHIVE check|time");
        const std::string mode = argv[1];
        const auto input = load(argv[2]);
        if (mode == "encode-ace" && argc == 3) ace_encode(input);
        else if (mode == "encode-zstd" && (argc == 3 || argc == 4)) zstd_encode(input, argc == 4 ? std::stoul(argv[3]) : frame);
        else if (mode == "offsets" && argc == 3) {
            for (const size_t offset : region_offsets(input.size())) std::cout << offset << '\n';
        }
        else if (mode == "decode-ace" && argc == 5) {
            Bytes decoded(std::stoull(argv[3]));
            const auto n = aceapex_decompress_mt(input.data(), input.size(), decoded.data(), decoded.size(), std::stoi(argv[4]));
            require(n >= 0 && static_cast<size_t>(n) == decoded.size(), "ACEAPEX decode");
            output(decoded, n);
        } else if (mode == "region" && argc == 6) {
            const std::string stage = argv[5];
            require(stage == "time" || stage == "check", "unknown region stage");
            region(argv[3], input, argv[4], stage == "time");
        } else throw std::runtime_error("invalid access arguments");
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
