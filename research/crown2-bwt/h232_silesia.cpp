#include "archive_h23.hpp"
#include "baseline_archive.hpp"
#include "phase_hooks.hpp"

#include <algorithm>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sched.h>
#include <span>
#include <stdexcept>
#include <string_view>

namespace crown2phase {
thread_local Times* h24_active = nullptr;
}

namespace {
namespace fs = std::filesystem;
using crown2h23::Bytes;
using crown2h23::Entropy;
constexpr std::size_t CorpusBytes = 211'947'520;
constexpr std::size_t BlockBytes = 8 * 1024 * 1024;
constexpr std::size_t MaximumFile = CorpusBytes + 1024 * 1024;
constexpr std::string_view Magic = "C2BWT001";

void require(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

Bytes read_file(const fs::path& path) {
    require(fs::is_regular_file(fs::symlink_status(path)), "expected a regular file");
    const auto size = fs::file_size(path);
    require(size > 0 && size <= MaximumFile, "file size outside the final harness bound");
    Bytes data(size);
    std::ifstream file(path, std::ios::binary);
    require(bool(file.read(reinterpret_cast<char*>(data.data()), data.size())) &&
            file.peek() == std::char_traits<char>::eof() && !file.bad(), "file read failed");
    return data;
}

void write_bytes(std::ofstream& file, const Bytes& data) {
    require(bool(file.write(reinterpret_cast<const char*>(data.data()), data.size())), "archive write failed");
}

std::uint32_t little_u32(std::span<const std::uint8_t> bytes) {
    return std::uint32_t(bytes[0]) | std::uint32_t(bytes[1]) << 8 |
           std::uint32_t(bytes[2]) << 16 | std::uint32_t(bytes[3]) << 24;
}

struct Streams {
    Bytes frame, block, output;

    bool decode_generic(std::span<const std::uint8_t> archive, std::size_t size, std::string& error) {
        output.resize(size);
        std::size_t offset = 0;
        while (offset < size) {
            const auto step = std::min(BlockBytes, size - offset);
            if (archive.size() < crown2h23::ArchiveHeaderBytes ||
                std::memcmp(archive.data(), Magic.data(), Magic.size()) != 0 ||
                little_u32(archive.subspan(8, 4)) != step) {
                error = "invalid generic stream block header";
                return false;
            }
            const auto frame_size = little_u32(archive.subspan(16, 4));
            if (frame_size < crown2h23::ArchiveHeaderBytes || frame_size > archive.size()) {
                error = "invalid generic stream frame length";
                return false;
            }
            const auto view = archive.first(frame_size);
            frame.assign(view.begin(), view.end());
            if (!crown2h23::decode(frame, static_cast<std::uint32_t>(step), block, error)) return false;
            require(block.size() == step, "decoder returned an unexpected block length");
            std::memcpy(output.data() + offset, block.data(), step);
            archive = archive.subspan(frame_size);
            offset += step;
        }
        if (archive.empty()) return true;
        error = "trailing generic stream data";
        return false;
    }

    bool decode(bool bsc, const Bytes& archive, std::size_t size, std::string& error) {
        if (bsc) return crown2::baseline_archive_decode(archive, static_cast<std::uint32_t>(size), output, error);
        return decode_generic(archive, size, error);
    }
};

void encode(const Bytes& original, const fs::path& folder) {
    require(fs::create_directory(folder), "archive staging folder already exists");
    std::string error;
    Bytes reference;
    if (!crown2::baseline_archive_encode(original, reference, error)) throw std::runtime_error(error);
    std::ofstream bsc(folder / "bsc.packet", std::ios::binary);
    write_bytes(bsc, reference);
    bsc.close();
    require(bool(bsc), "reference file close failed");

    std::ofstream generic(folder / "generic.packet", std::ios::binary);
    std::cout << "index,raw_bytes,v3_bytes,qfcdf_bytes,chosen,filter\n";
    for (std::size_t offset = 0; offset < original.size(); offset += BlockBytes) {
        const auto size = std::min(BlockBytes, original.size() - offset);
        const Bytes block(original.begin() + offset, original.begin() + offset + size);
        Bytes v3, cdf;
        crown2h23::ArchiveChoice v3_choice, cdf_choice;
        if (!crown2h23::encode(block, Entropy::V3, v3, v3_choice, error) ||
            !crown2h23::encode(block, Entropy::QFCdf, cdf, cdf_choice, error)) {
            throw std::runtime_error("candidate block " + std::to_string(offset / BlockBytes) + ": " + error);
        }
        const bool cdf_wins = cdf.size() < v3.size();
        write_bytes(generic, cdf_wins ? cdf : v3);
        std::cout << offset / BlockBytes << ',' << size << ',' << v3.size() << ',' << cdf.size() << ','
                  << (cdf_wins ? "QFCdf" : "V3") << ','
                  << static_cast<unsigned>((cdf_wins ? cdf_choice : v3_choice).filter) << '\n';
    }
    generic.close();
    require(bool(generic), "candidate file close failed");
}

void probe(bool bsc, bool timed, const Bytes& original, const Bytes& archive) {
    Streams streams;
    std::string error;
    const auto decode = [&] {
        if (!streams.decode(bsc, archive, original.size(), error)) throw std::runtime_error(error);
    };
    std::uint64_t warmup = 0, whole = 0, repeats = 0;
    if (timed) {
        cpu_set_t affinity;
        CPU_ZERO(&affinity);
        require(sched_getaffinity(0, sizeof(affinity), &affinity) == 0 && CPU_ISSET(0, &affinity) &&
                CPU_COUNT(&affinity) == 1, "timed comparison requires CPU0 only");
        const auto warm_start = crown2phase::thread_ns();
        do {
            decode();
            warmup = crown2phase::thread_ns() - warm_start;
        } while (warmup < 250'000'000);
        require(streams.output == original, "warmup output differs");
        do {
            const auto start = crown2phase::monotonic_ns();
            decode();
            whole += crown2phase::monotonic_ns() - start;
            ++repeats;
        } while (whole < 1'000'000'000 || repeats < 2);
        require(streams.output == original, "timed output differs");
    } else {
        decode();
        require(streams.output == original, "round trip differs");
        auto damaged = archive;
        damaged[damaged.size() / 2] ^= 1;
        require(!streams.decode(bsc, damaged, original.size(), error), "changed byte was accepted");
        damaged = archive;
        damaged.pop_back();
        require(!streams.decode(bsc, damaged, original.size(), error), "truncated archive was accepted");
    }
    std::cout << "{\"status\":\"PASS\",\"original_bytes\":" << original.size()
              << ",\"archive_bytes\":" << archive.size() << ",\"restored_equal\":true";
    if (timed)
        std::cout << ",\"warm_cpu_ns\":" << warmup << ",\"whole_ns\":" << whole << ",\"repeats\":" << repeats;
    else
        std::cout << ",\"negative_rejected\":true";
    std::cout << "}\n";
}
} // namespace

int main(int argc, char** argv) {
    try {
        if (argc == 4 && std::string_view(argv[1]) == "encode") {
            encode(read_file(argv[2]), argv[3]);
            return 0;
        }
        require(argc == 9 && std::string_view(argv[1]) == "--role" &&
                std::string_view(argv[3]) == "--input" && std::string_view(argv[5]) == "--archive" &&
                std::string_view(argv[7]) == "--mode", "unexpected judge arguments");
        const std::string_view role(argv[2]), mode(argv[8]);
        require((role == "h24" || role == "bsc") && (mode == "time" || mode == "verify"), "unknown role or mode");
        probe(role == "bsc", mode == "time", read_file(argv[4]), read_file(argv[6]));
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
