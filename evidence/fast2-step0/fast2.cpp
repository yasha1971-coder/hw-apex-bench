#include "aceapex.h"
#include "interleave.h"
#include "misa77/misa77.h"

#include <chrono>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

using Bytes = std::vector<uint8_t>;
using Clock = std::chrono::steady_clock;
namespace fs = std::filesystem;

Bytes load(const fs::path& path) {
    Bytes result(fs::file_size(path));
    std::ifstream stream(path, std::ios::binary);
    if (!stream.read(reinterpret_cast<char*>(result.data()), result.size())) throw std::runtime_error(path.string());
    return result;
}

void save(const fs::path& path, const Bytes& data, size_t size) {
    std::ofstream stream(path, std::ios::binary);
    if (!stream.write(reinterpret_cast<const char*>(data.data()), size)) throw std::runtime_error(path.string());
}

void verify(const Bytes& input, const Bytes& output) {
    if (memcmp(input.data(), output.data(), input.size()) != 0) throw std::runtime_error("reconstruction mismatch");
}

void prepare(const fs::path& input_path, const fs::path& archive_path, const std::string& codec, int level) {
    const Bytes input = load(input_path);
    Bytes output(misa77::decompressed_buffer_bound(input.size()));
    if (output.size() < input.size()) throw std::runtime_error("output bound");
    if (codec == "ace") {
        Bytes archive(aceapex_compress_bound(input.size()));
        const auto size = aceapex_compress(input.data(), input.size(), archive.data(), archive.size(), level, 1);
        if (size <= 0 || aceapex_decompress_ex(archive.data(), size, output.data(), output.size(), 1, ACEAPEX_VERIFY_XXH3) != int64_t(input.size())) {
            throw std::runtime_error("ACEAPEX archive or verified decode");
        }
        verify(input, output);
        save(archive_path, archive, size);
    } else if (codec == "misa") {
        const misa77::config config(level);
        Bytes archive(misa77::compress_bound(input.size(), config));
        const auto size = misa77::compress(input.data(), input.size(), archive.data(), archive.size(), config);
        if (size == 0 || size > archive.size() || misa77::decompress(archive.data(), size, output.data(), output.size()) != input.size()) {
            throw std::runtime_error("misa77 archive or decode");
        }
        verify(input, output);
        save(archive_path, archive, size);
    } else {
        throw std::runtime_error("unknown encoder");
    }
    std::cout << codec << '\t' << level << '\t' << input.size() << '\t' << fs::file_size(archive_path) << "\tbyte-equal\n";
}

class PerfGate {
    std::ofstream control;
    std::ifstream ack;

public:
    PerfGate() {
        if (const char* path = getenv("FAST2_PERF_CONTROL")) {
            control.open(path);
            if (const char* response = getenv("FAST2_PERF_ACK")) ack.open(response);
            if (!control || !ack) throw std::runtime_error("opening perf FIFOs");
        }
    }

    void set(const char* action) {
        if (!control.is_open()) return;
        control << action << '\n' << std::flush;
        std::string line;
        if (!std::getline(ack, line)) throw std::runtime_error("reading perf acknowledgement");
        // perf 5.15 writes the trailing NUL after the newline on its ACK FIFO.
        line.erase(0, line.find_first_not_of('\0'));
        if (line != "ack") throw std::runtime_error("invalid perf acknowledgement");
    }
};

void measure(const fs::path& input_path, const fs::path& archive_path, const std::string& variant, double seconds) {
    const Bytes input = load(input_path);
    const Bytes archive = load(archive_path);
    Bytes output(misa77::decompressed_buffer_bound(input.size()), 0xff);
    if (output.size() < input.size()) throw std::runtime_error("output bound");
    const size_t length = input.size();
    auto run = [&] {
        bool valid;
        if (variant == "misa") valid = misa77::decompress(archive.data(), archive.size(), output.data(), output.size()) == length;
        else if (variant == "stock") valid = aceapex_decompress_mt(archive.data(), archive.size(), output.data(), output.size(), 1) == int64_t(length);
        else if (variant == "k1") valid = interleave<1>(archive.data(), archive.size(), output.data(), length);
        else if (variant == "k2") valid = interleave<2>(archive.data(), archive.size(), output.data(), length);
        else if (variant == "k4") valid = interleave<4>(archive.data(), archive.size(), output.data(), length);
        else throw std::runtime_error("unknown decoder");
        if (!valid) throw std::runtime_error("decode failed");
    };

    run();
    verify(input, output);
    PerfGate gate;
    const auto warm_start = Clock::now();
    while (Clock::now() - warm_start < std::chrono::milliseconds(250)) run();
    gate.set("enable");
    const auto start = Clock::now();
    size_t iterations = 0;
    double elapsed;
    do {
        run();
        ++iterations;
        elapsed = std::chrono::duration<double>(Clock::now() - start).count();
    } while (elapsed < seconds);
    gate.set("disable");
    verify(input, output);
    std::cout << std::setprecision(12) << length << '\t' << archive.size() << '\t' << iterations << '\t'
              << elapsed << '\t' << (length * double(iterations) / elapsed / 1e6) << "\tbyte-equal\n";
}

int main(int argc, char** argv) try {
    if (argc != 6) throw std::runtime_error("fast2 prepare INPUT ARCHIVE {ace,misa} LEVEL | fast2 measure INPUT ARCHIVE VARIANT SECONDS");
    const std::string action(argv[1]);
    if (action == "prepare") prepare(argv[2], argv[3], argv[4], std::stoi(argv[5]));
    else if (action == "measure") measure(argv[2], argv[3], argv[4], std::stod(argv[5]));
    else throw std::runtime_error("unknown action");
    return 0;
} catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 1;
}
