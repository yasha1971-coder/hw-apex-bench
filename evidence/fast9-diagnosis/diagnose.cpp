#include "aceapex.h"
#include "benchmark_buffer.h"
#include <misa77/misa77.h>

#include <algorithm>
#include <chrono>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>

namespace {

using Clock = std::chrono::steady_clock;
namespace fs = std::filesystem;
constexpr size_t page = 2 * 1024 * 1024;
using HeapBuffer = std::unique_ptr<uint8_t, decltype(&std::free)>;

void read(const fs::path& path, uint8_t* data, size_t size) {
    std::ifstream file(path, std::ios::binary);
    if (!file.read(reinterpret_cast<char*>(data), size)) throw std::runtime_error("read input");
}

HeapBuffer heap_buffer(size_t size, bool prefault) {
    HeapBuffer allocation(static_cast<uint8_t*>(std::malloc(size)), &std::free);
    if (!allocation) throw std::runtime_error("malloc");
    if (prefault) {
        volatile uint8_t* bytes = allocation.get();
        for (size_t i = 0; i < size; ++i) bytes[i] = 0;
    } else {
        std::memset(allocation.get(), 0, size);
    }
    return allocation;
}

size_t anon_huge_bytes(const uint8_t* ptr) {
    const auto address = reinterpret_cast<uintptr_t>(ptr);
    std::ifstream map("/proc/self/smaps");
    bool found = false;
    for (std::string line; std::getline(map, line);) {
        unsigned long begin, end;
        if (std::sscanf(line.c_str(), "%lx-%lx", &begin, &end) == 2) {
            found = begin <= address && address < end;
        } else if (found) {
            size_t kib;
            if (std::sscanf(line.c_str(), "AnonHugePages: %zu kB", &kib) == 1) return kib * 1024;
        }
    }
    throw std::runtime_error("buffer mapping unavailable");
}

void measure(const fs::path& source, const fs::path& archive, bool fast9, bool huge, bool prefault, bool tb_timer) {
    const size_t length = fs::file_size(source), stored = fs::file_size(archive);
    std::vector<uint8_t> reference(length);
    read(source, reference.data(), length);
    const size_t output_bound = misa77::decompressed_buffer_bound(length);
    std::unique_ptr<BenchmarkBuffer> huge_in, huge_out;
    HeapBuffer source_reserve(nullptr, &std::free), heap_in(nullptr, &std::free), heap_out(nullptr, &std::free);
    uint8_t *in, *out;
    if (huge) {
        huge_in = std::make_unique<BenchmarkBuffer>(stored);
        huge_out = std::make_unique<BenchmarkBuffer>(output_bound);
        in = huge_in->data();
        out = huge_out->data();
        std::memset(out, 0xff, output_bound);
    } else {
        // TurboBench plugfile: source, compressed-output and decoded-output
        // allocations in that order, with fac=1.3, INOVD=4096 and -C3.
        source_reserve = heap_buffer(length + 4096, prefault);
        heap_in = heap_buffer(static_cast<size_t>(length * 1.3) + 10 * 1024 * 1024, prefault);
        heap_out = heap_buffer((length + 4096) * 3, prefault);
        in = heap_in.get();
        out = heap_out.get();
    }
    read(archive, in, stored);
    const auto in_huge = anon_huge_bytes(in), out_huge = anon_huge_bytes(out);
    const auto in_offset = reinterpret_cast<uintptr_t>(in) & 4095u;
    const auto out_offset = reinterpret_cast<uintptr_t>(out) & 4095u;
    if (huge ? (in_huge != ((stored + page - 1) / page) * page ||
                out_huge != ((output_bound + page - 1) / page) * page || in_offset || out_offset)
             : (in_huge || out_huge || in_offset != 16 || out_offset != 16)) {
        throw std::runtime_error("unexpected huge-page backing or malloc alignment");
    }

    const auto decode = [&] {
        const bool valid = fast9
            ? aceapex_decompress_mt(in, stored, out, length, 1) == static_cast<int64_t>(length)
            : misa77::decompress(in, stored, out, output_bound) == length;
        if (!valid) throw std::runtime_error("decode length");
    };
    const auto check = [&] {
        if (std::memcmp(out, reference.data(), length)) throw std::runtime_error("round-trip byte mismatch");
    };
    decode();
    check();
    if (!tb_timer) {
        const auto warm = Clock::now();
        while (Clock::now() - warm < std::chrono::milliseconds(250)) decode();
    }
    const auto start = Clock::now();
    double elapsed;
    size_t iterations = 0;
    do {
        decode();
        ++iterations;
        elapsed = std::chrono::duration<double>(Clock::now() - start).count();
    } while (elapsed < 1);
    double best = elapsed;
    if (tb_timer) {
        for (unsigned batch = 1; batch < 3; ++batch) {
            const auto batch_start = Clock::now();
            for (size_t i = 0; i < iterations; ++i) decode();
            best = std::min(best, std::chrono::duration<double>(Clock::now() - batch_start).count());
        }
    }
    check();
    std::cout << std::setprecision(12) << length << '\t' << stored << '\t' << iterations << '\t' << elapsed << '\t'
              << best << '\t' << length * double(iterations) / best / 1e6 << '\t' << in_offset << '\t'
              << out_offset << '\t' << in_huge << '\t' << out_huge << "\tbyte-equal\n";
}

} // namespace

int main(int argc, char** argv) {
    try {
        if (argc != 6) return 2;
        const std::string point = argv[3], memory = argv[4], timer = argv[5];
        if ((point != "fast9" && point != "misa3") || (memory != "huge" && memory != "malloc" && memory != "prefault") ||
            (timer != "steady" && timer != "tb")) return 2;
        measure(argv[1], argv[2], point == "fast9", memory == "huge", memory == "prefault", timer == "tb");
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
