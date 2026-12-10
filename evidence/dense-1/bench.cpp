#include "benchmark_buffer.h"
#include "dense.h"
#include <misa77/misa77.h>

#include <chrono>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>

namespace {

using dense1::Bytes;
namespace fs = std::filesystem;
using Clock = std::chrono::steady_clock;

void read(const fs::path& path, uint8_t* data, size_t size) {
    std::ifstream input(path, std::ios::binary);
    if (!input.read(reinterpret_cast<char*>(data), size)) throw std::runtime_error("read input");
}

Bytes load(const fs::path& path) {
    Bytes data(fs::file_size(path));
    read(path, data.data(), data.size());
    return data;
}

void prepare(const fs::path& source, const fs::path& archive, int level) {
    const auto raw = load(source);
    const auto options = misa77::config(level);
    Bytes encoded(misa77::compress_bound(raw.size(), options));
    const size_t size = misa77::compress(raw.data(), raw.size(), encoded.data(), encoded.size(), options);
    if (!size || size > encoded.size()) throw std::runtime_error("misa77 compression");
    Bytes output(misa77::decompressed_buffer_bound(raw.size()));
    if (misa77::decompress(encoded.data(), size, output.data(), output.size()) != raw.size() ||
            std::memcmp(raw.data(), output.data(), raw.size())) throw std::runtime_error("reference round trip");
    std::ofstream file(archive, std::ios::binary);
    if (!file.write(reinterpret_cast<const char*>(encoded.data()), size)) throw std::runtime_error("write reference");
    std::cout << level << '\t' << raw.size() << '\t' << size << "\tbyte-equal\n";
}

void measure(const fs::path& source, const fs::path& file, const std::string& codec, double seconds) {
    const auto raw = load(source);
    BenchmarkBuffer archive(fs::file_size(file));
    BenchmarkBuffer output(misa77::decompressed_buffer_bound(raw.size()));
    read(file, archive.data(), archive.size());
    std::memset(output.data(), 0xa5, output.size());
    if (const char* path = std::getenv("FAST2_PAGE_LOG")) {
        std::ofstream log(path);
        log << codec << '\t' << archive.size() << '\t' << archive.huge_bytes() << '\t'
            << output.size() << '\t' << output.huge_bytes() << '\n';
    }
    const bool dense = codec == "dense";
    const auto decode = [&] {
        const bool equal = dense
            ? dense1::decode(archive.data(), archive.size(), output.data(), raw.size())
            : misa77::decompress(archive.data(), archive.size(), output.data(), output.size()) == raw.size();
        if (!equal) throw std::runtime_error("decode result");
    };
    const auto compare = [&] {
        if (std::memcmp(raw.data(), output.data(), raw.size())) throw std::runtime_error("round-trip bytes");
    };
    decode();
    compare();
    const auto warm = Clock::now();
    while (Clock::now() - warm < std::chrono::milliseconds(250)) decode();
    const auto start = Clock::now();
    double elapsed;
    size_t iterations = 0;
    do {
        decode();
        ++iterations;
        elapsed = std::chrono::duration<double>(Clock::now() - start).count();
    } while (elapsed < seconds);
    compare();
    std::cout << std::setprecision(12) << raw.size() << '\t' << archive.size() << '\t' << iterations
              << '\t' << elapsed << '\t' << raw.size() * double(iterations) / elapsed / 1e6 << "\tbyte-equal\n";
}
}

int main(int argc, char** argv) {
    try {
        if (argc < 5) return 2;
        const std::string mode = argv[1], codec = argv[4];
        if (mode == "prepare" && argc == 5) prepare(argv[2], argv[3], std::stoi(codec));
        else if (mode == "measure" && argc == 6 && (codec == "dense" || codec == "misa")) {
            measure(argv[2], argv[3], codec, std::stod(argv[5]));
        } else return 2;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
