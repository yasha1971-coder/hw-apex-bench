#include "zstd_seekable.h"
#include "htslib/bgzf.h"
#include "zlib.h"
extern "C" {
#include "hfile_internal.h"
struct aceapex_dec;
aceapex_dec* aceapex_dec_open(const void*, size_t);
int64_t aceapex_dec_region(aceapex_dec*, void*, size_t, uint64_t, uint64_t);
void aceapex_dec_close(aceapex_dec*);
}

#include <algorithm>
#include <chrono>
#include <cerrno>
#include <cstring>
#include <fstream>
#include <functional>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <vector>

using Bytes = std::vector<char>;
using Clock = std::chrono::steady_clock;

static void require(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}

static Bytes load(const char* path) {
    std::ifstream input(path, std::ios::binary | std::ios::ate);
    require(bool(input), path);
    Bytes bytes(static_cast<size_t>(input.tellg()));
    input.seekg(0);
    require(bool(input.read(bytes.data(), bytes.size())), path);
    return bytes;
}

struct Work { size_t archive = 0, decoded = 0; };
static Work* counted = nullptr;
static bool ace_active = false;

extern "C" void cab_ace_chunk(size_t bytes) {
    if (counted) counted->archive += bytes;
}

extern "C" void cab_zstd_decoded(size_t bytes) {
    if (counted && !ace_active) counted->decoded += bytes;
}

extern "C" int cab_region_inflate(z_streamp stream, int flush) {
    const auto previous = stream->total_out;
    const int result = inflate(stream, flush);
    if (counted) counted->decoded += stream->total_out - previous;
    return result;
}

struct File { const Bytes* data; size_t pos = 0; };

static size_t copy_from(File& file, void* output, size_t length) {
    length = std::min(length, file.data->size() - file.pos);
    std::memcpy(output, file.data->data() + file.pos, length);
    file.pos += length;
    if (counted) counted->archive += length;
    return length;
}

static int64_t seek_file(File& file, int64_t offset, int origin) {
    if (origin == SEEK_CUR) offset += file.pos;
    if (origin == SEEK_END) offset += file.data->size();
    if (offset < 0 || static_cast<uint64_t>(offset) > file.data->size()) {
        errno = EINVAL;
        return -1;
    }
    return file.pos = static_cast<size_t>(offset);
}

static int zread(void* state, void* output, size_t length) {
    return copy_from(*static_cast<File*>(state), output, length) == length ? 0 : -1;
}

static int zseek(void* state, long long offset, int origin) {
    return seek_file(*static_cast<File*>(state), offset, origin) < 0 ? -1 : 0;
}

struct HFile { hFILE base; File file; };
static ssize_t hread_ram(hFILE* stream, void* output, size_t length) {
    return copy_from(reinterpret_cast<HFile*>(stream)->file, output, length);
}
static off_t hseek_ram(hFILE* stream, off_t offset, int origin) {
    return seek_file(reinterpret_cast<HFile*>(stream)->file, offset, origin);
}
static int hclose_ram(hFILE*) { return 0; }
static hFILE* hopen_ram(const Bytes& bytes) {
    static const hFILE_backend backend{hread_ram, nullptr, hseek_ram, nullptr, hclose_ram};
    hFILE* base = hfile_init(sizeof(HFile), "r", 4096);
    require(bool(base), "RAM hFILE");
    base->backend = &backend;
    reinterpret_cast<HFile*>(base)->file = {&bytes, 0};
    return base;
}

static uint64_t little(const char* bytes, size_t length) {
    uint64_t result = 0;
    for (size_t i = 0; i < length; ++i) result |= uint64_t(static_cast<unsigned char>(bytes[i])) << (8 * i);
    return result;
}

static int measure(int argc, char** argv) {
    require(argc == 10, "usage: region RAW CODEC ARCHIVE INDEX|- G READ OFFSETS check|time|count BATCHES");
    const Bytes raw = load(argv[1]);
    const std::string codec = argv[2];
    const Bytes archive = load(argv[3]);
    const size_t g = std::stoul(argv[5]);
    const size_t read_size = std::stoul(argv[6]);
    const std::string mode = argv[8];
    const int batches = std::stoi(argv[9]);
    require(g && read_size && read_size <= raw.size() && batches > 0, "invalid region grid");
    std::ifstream trace(argv[7]);
    std::vector<size_t> offsets;
    for (size_t offset; trace >> offset;) {
        require(offset <= raw.size() - read_size, "invalid request offset");
        offsets.push_back(offset);
    }
    require(!offsets.empty() && trace.eof(), "invalid request trace");
    std::unique_ptr<aceapex_dec, decltype(&aceapex_dec_close)> ace(nullptr, aceapex_dec_close);
    std::unique_ptr<ZSTD_seekable, decltype(&ZSTD_seekable_free)> zstd(nullptr, ZSTD_seekable_free);
    std::unique_ptr<BGZF, decltype(&bgzf_close)> bgzf(nullptr, bgzf_close);
    File zfile{&archive};
    std::function<bool(char*, size_t, size_t)> read;
    const size_t blocks = (raw.size() + g - 1) / g;
    size_t previous_ace = blocks;

    if (codec == "aceapex" || codec == "aceapex-interactive") {
        constexpr size_t table = 68;
        const bool fast = codec == "aceapex";
        require(archive.size() >= table && little(archive.data() + 8, 4) == (fast ? 3 : 2) &&
                little(archive.data() + 20, 4) == g && little(archive.data() + 24, 4) == blocks,
                "ACEAPEX block grid");
        if (fast) require(table + 8 * (blocks + 1) <= archive.size(), "ACEAPEX block table");
        ace.reset(aceapex_dec_open(archive.data(), archive.size()));
        require(bool(ace), "ACEAPEX archive open");
        ace_active = true;
        read = [&](char* dst, size_t offset, size_t length) {
            if (counted) {
                for (size_t block = offset / g; block <= (offset + length - 1) / g; ++block) {
                    if (block == previous_ace) continue;
                    if (fast) {
                        const auto start = little(archive.data() + table + block * 8, 8);
                        const auto stop = little(archive.data() + table + (block + 1) * 8, 8);
                        require(start <= stop && stop <= archive.size(), "ACEAPEX invalid block span");
                        counted->archive += stop - start;
                    }
                    counted->decoded += std::min(g, raw.size() - block * g);
                    previous_ace = block;
                }
            }
            return aceapex_dec_region(ace.get(), dst, length, offset, length) == static_cast<int64_t>(length);
        };
    } else if (codec == "zstd") {
        zstd.reset(ZSTD_seekable_create());
        require(zstd && !ZSTD_isError(ZSTD_seekable_initAdvanced(zstd.get(), {&zfile, zread, zseek})), "zstd archive open");
        const size_t frames = ZSTD_seekable_getNumFrames(zstd.get());
        require(frames == blocks || (frames == blocks + 1 &&
                ZSTD_seekable_getFrameDecompressedSize(zstd.get(), blocks) == 0), "zstd frame count");
        for (size_t i = 0; i < blocks; ++i) {
            require(ZSTD_seekable_getFrameDecompressedOffset(zstd.get(), i) == i * g &&
                    ZSTD_seekable_getFrameDecompressedSize(zstd.get(), i) == std::min(g, raw.size() - i * g),
                    "zstd frame grid");
        }
        read = [&](char* dst, size_t offset, size_t length) {
            return ZSTD_seekable_decompress(zstd.get(), dst, length, offset) == length;
        };
    } else {
        require(codec == "bgzf", "unknown codec");
        const Bytes index = load(argv[4]);
        bgzf.reset(bgzf_hopen(hopen_ram(archive), "r"));
        require(bool(bgzf), "BGZF archive open");
        auto* sidecar = hopen_ram(index);
        const int loaded = bgzf_index_load_hfile(bgzf.get(), sidecar, "RAM index");
        require(hclose(sidecar) == 0 && loaded == 0, "BGZF index open");
        read = [&](char* dst, size_t offset, size_t length) {
            return bgzf_useek(bgzf.get(), offset, SEEK_SET) == 0 &&
                   bgzf_read(bgzf.get(), dst, length) == static_cast<ssize_t>(length);
        };
    }

    Bytes output(std::max(g, read_size));
    auto query = [&](size_t offset, size_t length, bool check) {
        require(read(output.data(), offset, length), "region read failed");
        if (check) require(std::memcmp(output.data(), raw.data() + offset, length) == 0, "region bytes differ");
    };
    if (mode == "check") {
        for (size_t offset = 0; offset < raw.size(); offset += g) query(offset, std::min(g, raw.size() - offset), true);
        for (const auto offset : offsets) query(offset, read_size, true);
    } else if (mode == "count") {
        for (size_t offset : offsets) {
            Work work;
            counted = &work;
            query(offset, read_size, true);
            counted = nullptr;
            std::cout << work.archive << ' ' << work.decoded << '\n';
        }
    } else {
        require(mode == "time", "invalid mode");
        const auto end = Clock::now() + std::chrono::milliseconds(250);
        do { for (const auto offset : offsets) query(offset, read_size, true); } while (Clock::now() < end);
        std::vector<int64_t> elapsed(offsets.size());
        for (int batch = 0; batch < batches; ++batch) {
            for (size_t i = 0; i < offsets.size(); ++i) {
                const auto start = Clock::now();
                query(offsets[i], read_size, false);
                elapsed[i] = std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now() - start).count();
                require(std::memcmp(output.data(), raw.data() + offsets[i], read_size) == 0, "timed region differs");
            }
            for (const auto ns : elapsed) std::cout << ns << ' ';
            std::cout << '\n';
        }
    }
    return 0;
}

int main(int argc, char** argv) {
    try { return measure(argc, argv); }
    catch (const std::exception& error) { std::cerr << error.what() << '\n'; return 1; }
}
