#include "aceapex.h"
#include "benchmark_buffer.h"
#include <misa77/misa77.h>

#include <chrono>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {

using Clock = std::chrono::steady_clock;
using Bytes = std::vector<uint8_t>;
namespace fs = std::filesystem;

void read(const fs::path& path, uint8_t* buffer, size_t bytes) {
    std::ifstream file(path, std::ios::binary);
    if (!file.read(reinterpret_cast<char*>(buffer), bytes)) throw std::runtime_error("read input");
}

Bytes read(const fs::path& path) {
    Bytes input(fs::file_size(path));
    read(path, input.data(), input.size());
    return input;
}

void verify(const Bytes& input, const uint8_t* output) {
    if (std::memcmp(input.data(), output, input.size())) throw std::runtime_error("round-trip byte mismatch");
}

size_t compress(const Bytes& input, Bytes& archive, const std::string& variant) {
    if (variant == "fast9") {
        const auto stored = aceapex_compress(input.data(), input.size(), archive.data(), archive.size(), 9, 1);
        if (stored <= 0 || static_cast<size_t>(stored) > archive.size()) throw std::runtime_error("fast9 compression");
        return static_cast<size_t>(stored);
    }
    const auto stored = misa77::compress(input.data(), input.size(), archive.data(), archive.size(), misa77::config(3));
    if (!stored || stored > archive.size()) throw std::runtime_error("misa77 compression");
    return stored;
}

void prepare(const fs::path& input_path, const fs::path& archive_path, const std::string& variant) {
    const auto input = read(input_path);
    Bytes archive(variant == "fast9" ? aceapex_compress_bound(input.size())
                                     : misa77::compress_bound(input.size(), misa77::config(3)));
    const auto stored = compress(input, archive, variant);
    Bytes output(misa77::decompressed_buffer_bound(input.size()));
    const bool good = variant == "fast9"
        ? aceapex_decompress_ex(archive.data(), stored, output.data(), output.size(), 1, ACEAPEX_VERIFY_XXH3)
            == static_cast<int64_t>(input.size())
        : misa77::decompress(archive.data(), stored, output.data(), output.size()) == input.size();
    if (!good) throw std::runtime_error("verified decode");
    verify(input, output.data());
    {
        std::ofstream file(archive_path, std::ios::binary);
        if (!file.write(reinterpret_cast<const char*>(archive.data()), stored)) throw std::runtime_error("save archive");
    }
    std::cout << variant << '\t' << input.size() << '\t' << stored << "\tbyte-equal\n";
}

void measure(const fs::path& source, const fs::path& archive_path, const std::string& variant, double seconds) {
    const auto input = read(source);
    BenchmarkBuffer archive(fs::file_size(archive_path));
    BenchmarkBuffer output(misa77::decompressed_buffer_bound(input.size()));
    read(archive_path, archive.data(), archive.size());
    std::memset(output.data(), 0xff, output.size());
    if (const char* path = std::getenv("FAST2_PAGE_LOG")) {
        std::ofstream log(path);
        log << variant << '\t' << archive.size() << '\t' << archive.huge_bytes() << '\t'
            << output.size() << '\t' << output.huge_bytes() << '\n';
    }
    const auto decode = [&] {
        const bool good = variant == "fast9"
            ? aceapex_decompress_mt(archive.data(), archive.size(), output.data(), input.size(), 1)
                == static_cast<int64_t>(input.size())
            : misa77::decompress(archive.data(), archive.size(), output.data(), output.size()) == input.size();
        if (!good) throw std::runtime_error("decode return length");
    };
    decode();
    verify(input, output.data());
    const auto warm = Clock::now();
    while (Clock::now() - warm < std::chrono::milliseconds(250)) decode();
    const auto start = Clock::now();
    size_t iterations = 0;
    double elapsed;
    do {
        decode();
        ++iterations;
        elapsed = std::chrono::duration<double>(Clock::now() - start).count();
    } while (elapsed < seconds);
    verify(input, output.data());
    std::cout << std::setprecision(12) << input.size() << '\t' << archive.size() << '\t' << iterations << '\t'
              << elapsed << '\t' << input.size() * double(iterations) / elapsed / 1e6 << "\tbyte-equal\n";
}

} // namespace

int main(int argc, char** argv) {
    try {
        if (argc < 5) return 2;
        const std::string mode = argv[1], variant = argv[4];
        if (variant != "fast9" && variant != "misa3") return 2;
        if (mode == "prepare" && argc == 5) prepare(argv[2], argv[3], variant);
        else if (mode == "measure" && argc == 6) measure(argv[2], argv[3], variant, std::stod(argv[5]));
        else return 2;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
