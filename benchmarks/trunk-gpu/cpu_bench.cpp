// In-memory archive decoder and persistent section readers for the trunk table.
#include "aceapex.h"
#include "htslib/bgzf.h"
#include "zstd_seekable.h"
extern "C" {
#include "hfile_internal.h"
struct aceapex_dec;
aceapex_dec* aceapex_dec_open(const void*, size_t);
int64_t aceapex_dec_region(aceapex_dec*, void*, size_t, uint64_t, uint64_t);
void aceapex_dec_close(aceapex_dec*);
}

#include <algorithm>
#include <atomic>
#include <cerrno>
#include <chrono>
#include <cstring>
#include <fstream>
#include <functional>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <thread>
#include <vector>

using Bytes = std::vector<char>;
using Clock = std::chrono::steady_clock;
static constexpr size_t seek_frame = 65536;

static void require(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}

static Bytes load(const char* path) {
    std::ifstream input(path, std::ios::binary | std::ios::ate);
    require(bool(input) && input.tellg() >= 0, path);
    Bytes bytes(static_cast<size_t>(input.tellg()));
    input.seekg(0);
    require(bool(input.read(bytes.data(), bytes.size())), path);
    return bytes;
}

static void write(const char* path, const Bytes& bytes) {
    std::ofstream output(path, std::ios::binary);
    require(bool(output.write(bytes.data(), bytes.size())), "output write failed");
}

// RAM-backed hFILE matching the region-check stand. Each reader owns its cursor.
struct HFile { hFILE base; const Bytes* data; size_t pos; };
static ssize_t hread_ram(hFILE* stream, void* output, size_t length) {
    auto& file = *reinterpret_cast<HFile*>(stream);
    length = std::min(length, file.data->size() - file.pos);
    std::memcpy(output, file.data->data() + file.pos, length);
    file.pos += length;
    return length;
}
static off_t hseek_ram(hFILE* stream, off_t offset, int origin) {
    auto& file = *reinterpret_cast<HFile*>(stream);
    if (origin == SEEK_CUR) offset += file.pos;
    if (origin == SEEK_END) offset += file.data->size();
    if (offset < 0 || static_cast<uint64_t>(offset) > file.data->size()) {
        errno = EINVAL;
        return -1;
    }
    file.pos = static_cast<size_t>(offset);
    return offset;
}
static int hclose_ram(hFILE*) { return 0; }
static hFILE* hopen_ram(const Bytes& bytes) {
    static const hFILE_backend backend{hread_ram, nullptr, hseek_ram, nullptr, hclose_ram};
    hFILE* base = hfile_init(sizeof(HFile), "r", 4096);
    require(bool(base), "RAM hFILE");
    base->backend = &backend;
    auto& file = *reinterpret_cast<HFile*>(base);
    file.data = &bytes;
    file.pos = 0;
    return base;
}

using Seek = std::unique_ptr<ZSTD_seekable, decltype(&ZSTD_seekable_free)>;
static Seek open_zstd(const Bytes& archive) {
    Seek decoder(ZSTD_seekable_create(), ZSTD_seekable_free);
    require(decoder && !ZSTD_isError(ZSTD_seekable_initBuff(decoder.get(), archive.data(), archive.size())),
            "seekable open");
    return decoder;
}

static void zstd_full(const Bytes& archive, Bytes& output, unsigned requested) {
    auto first = open_zstd(archive);
    const unsigned frames = ZSTD_seekable_getNumFrames(first.get());
    require(frames > 0, "empty zstd frame index");
    std::vector<size_t> offsets, lengths;
    size_t expected = 0;
    for (unsigned frame = 0; frame < frames; ++frame) {
        const auto offset = ZSTD_seekable_getFrameDecompressedOffset(first.get(), frame);
        const auto length = ZSTD_seekable_getFrameDecompressedSize(first.get(), frame);
        require(offset == expected && length <= output.size() - expected, "zstd frame extent");
        offsets.push_back(offset);
        lengths.push_back(length);
        expected += length;
    }
    require(expected == output.size(), "zstd output extent");
    const unsigned workers = std::min(frames, requested);
    std::atomic<bool> ok{true};
    auto range = [&](unsigned worker, Seek decoder) {
        for (unsigned frame = worker; frame < frames; frame += workers) {
            if (!lengths[frame]) continue;
            if (ZSTD_seekable_decompressFrame(decoder.get(), output.data() + offsets[frame], lengths[frame], frame) != lengths[frame])
                ok = false;
        }
    };
    if (workers == 1) {
        range(0, std::move(first));
    } else {
        std::vector<Seek> decoders;
        decoders.push_back(std::move(first));
        for (unsigned i = 1; i < workers; ++i) decoders.push_back(open_zstd(archive));
        std::vector<std::thread> threads;
        for (unsigned i = 1; i < workers; ++i) threads.emplace_back(range, i, std::move(decoders[i]));
        range(0, std::move(decoders[0]));
        for (auto& thread : threads) thread.join();
    }
    require(ok, "zstd frame decode failed");
}

static void zstd_encode(const Bytes& raw, const char* destination) {
    std::unique_ptr<ZSTD_seekable_CStream, decltype(&ZSTD_seekable_freeCStream)>
        stream(ZSTD_seekable_createCStream(), ZSTD_seekable_freeCStream);
    require(stream && !ZSTD_isError(ZSTD_seekable_initCStream(stream.get(), 3, 1, seek_frame)), "seekable encoder");
    std::ofstream file(destination, std::ios::binary);
    Bytes buffer(ZSTD_CStreamOutSize());
    ZSTD_inBuffer in{raw.data(), raw.size(), 0};
    while (in.pos < in.size) {
        ZSTD_outBuffer out{buffer.data(), buffer.size(), 0};
        require(!ZSTD_isError(ZSTD_seekable_compressStream(stream.get(), &out, &in)), "seekable encode");
        require(bool(file.write(buffer.data(), out.pos)), "seekable write");
    }
    for (;;) {
        ZSTD_outBuffer out{buffer.data(), buffer.size(), 0};
        auto remaining = ZSTD_seekable_endStream(stream.get(), &out);
        require(!ZSTD_isError(remaining), "seekable end stream");
        require(bool(file.write(buffer.data(), out.pos)), "seekable write");
        if (remaining == 0) break;
    }
}

static void full_decode(const std::string& codec, const Bytes& archive, Bytes& output, unsigned threads) {
    if (codec == "aceapex") {
        require(aceapex_decompress_ex(archive.data(), archive.size(), output.data(), output.size(), threads, ACEAPEX_VERIFY_XXH3)
                == static_cast<int64_t>(output.size()), "ACEAPEX decode");
    } else if (codec == "zstd") {
        zstd_full(archive, output, threads);
    } else {
        require(codec == "bgzf", "unknown codec");
        using Bgzf = std::unique_ptr<BGZF, decltype(&bgzf_close)>;
        Bgzf file(bgzf_hopen(hopen_ram(archive), "r"), bgzf_close);
        require(bool(file), "BGZF open");
        if (threads > 1) require(bgzf_mt(file.get(), threads, 64) == 0, "BGZF multithreading");
        require(bgzf_read(file.get(), output.data(), output.size()) == static_cast<ssize_t>(output.size()), "BGZF full decode");
        char trailing;
        require(bgzf_read(file.get(), &trailing, 1) == 0, "BGZF trailing output");
        require(bgzf_close(file.release()) == 0, "BGZF close");
    }
}

static void full(const std::string& codec, const Bytes& raw, const Bytes& packed, unsigned threads, const char* restored, bool timed) {
    Bytes output(raw.size());
    auto pass = [&]() {
        auto start = Clock::now();
        full_decode(codec, packed, output, threads);
        const auto elapsed = std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now() - start).count();
        require(output == raw, "full decode mismatch");
        return elapsed;
    };
    if (timed) {
        int64_t warm = 0;
        do { warm += pass(); } while (warm < 250000000);
        for (int repeat = 0; repeat < 6; ++repeat) {
            int64_t total = 0;
            size_t count = 0;
            do { total += pass(); ++count; } while (total < 1000000000);
            std::cout << total << ' ' << count << '\n';
        }
    } else pass();
    write(restored, output);
}

static void section(const std::string& codec, const Bytes& raw, const Bytes& packed, const char* index_path,
                    unsigned length, const char* trace_path, const char* restored, bool timed) {
    std::vector<size_t> offsets;
    std::ifstream trace(trace_path);
    for (size_t offset; trace >> offset;) {
        require(length <= raw.size() && offset <= raw.size() - length, "offset out of bounds");
        offsets.push_back(offset);
    }
    require(offsets.size() == 1000 && trace.eof(), "invalid request trace");
    std::unique_ptr<aceapex_dec, decltype(&aceapex_dec_close)> ace(nullptr, aceapex_dec_close);
    Seek zstd(nullptr, ZSTD_seekable_free);
    std::unique_ptr<BGZF, decltype(&bgzf_close)> bgzf(nullptr, bgzf_close);
    std::function<bool(char*, size_t)> query;
    if (codec == "aceapex") {
        ace.reset(aceapex_dec_open(packed.data(), packed.size()));
        require(bool(ace), "ACEAPEX open");
        query = [&](char* out, size_t offset) { return aceapex_dec_region(ace.get(), out, length, offset, length) == length; };
    } else if (codec == "zstd") {
        zstd = open_zstd(packed);
        query = [&](char* out, size_t offset) { return ZSTD_seekable_decompress(zstd.get(), out, length, offset) == length; };
    } else {
        require(codec == "bgzf", "unknown codec");
        bgzf.reset(bgzf_hopen(hopen_ram(packed), "r"));
        require(bool(bgzf), "BGZF open");
        const Bytes index = load(index_path);
        auto* sidecar = hopen_ram(index);
        const int loaded = bgzf_index_load_hfile(bgzf.get(), sidecar, "RAM index");
        require(hclose(sidecar) == 0 && loaded == 0, "BGZF index open");
        query = [&](char* out, size_t offset) { return bgzf_useek(bgzf.get(), offset, SEEK_SET) == 0 && bgzf_read(bgzf.get(), out, length) == length; };
    }
    Bytes out(length), verified(offsets.size() * length);
    auto batch = [&](bool measure) {
        std::vector<int64_t> timings(offsets.size());
        for (size_t i = 0; i < offsets.size(); ++i) {
            const auto start = Clock::now();
            const bool ok = query(out.data(), offsets[i]);
            const auto elapsed = std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now() - start).count();
            require(ok && !std::memcmp(raw.data() + offsets[i], out.data(), length), "section output differs");
            if (measure) timings[i] = elapsed;
            else std::memcpy(verified.data() + i * length, out.data(), length);
        }
        if (measure) for (size_t i = 0; i < timings.size(); ++i)
            std::cout << timings[i] << (i + 1 == timings.size() ? '\n' : ' ');
    };
    batch(false);
    if (timed) {
        auto end = Clock::now() + std::chrono::milliseconds(250);
        do { batch(false); } while (Clock::now() < end);
        // Six batches match full-decode ABBAAB, with groups assigned outside the timer.
        for (int round = 0; round < 6; ++round) batch(true);
    }
    write(restored, verified);
}

int main(int argc, char** argv) {
    try {
        if (argc == 4 && std::string(argv[1]) == "encode-zstd") {
            zstd_encode(load(argv[2]), argv[3]);
            return 0;
        }
        require(argc == 8 || argc == 10, "usage: cpu_bench full|section CODEC RAW ARCHIVE [INDEX] THREADS|LENGTH [TRACE] OUT check|time");
        const std::string operation = argv[1], codec = argv[2], mode = argv[argc - 1];
        require(mode == "time" || mode == "check", "bad mode");
        const Bytes raw = load(argv[3]), packed = load(argv[4]);
        if (operation == "full" && argc == 8) full(codec, raw, packed, std::stoul(argv[5]), argv[6], mode == "time");
        else if (operation == "section" && argc == 10) section(codec, raw, packed, argv[5], std::stoul(argv[6]), argv[7], argv[8], mode == "time");
        else throw std::runtime_error("invalid arguments");
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
