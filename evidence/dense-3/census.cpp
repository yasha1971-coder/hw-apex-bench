#include "dense.h"

#include <array>
#include <fstream>
#include <iostream>
#include <stdexcept>

namespace {

using dense1::Bytes;
using dense1::read;

Bytes load(const char* path) {
    std::ifstream file(path, std::ios::binary | std::ios::ate);
    if (!file) throw std::runtime_error("open file");
    const auto size = file.tellg();
    if (size < 0) throw std::runtime_error("file size");
    Bytes bytes(static_cast<size_t>(size));
    file.seekg(0);
    if (!bytes.empty() && !file.read(reinterpret_cast<char*>(bytes.data()), size)) {
        throw std::runtime_error("read file");
    }
    return bytes;
}

uint64_t fixed_bytes(unsigned stride, unsigned frames, uint64_t commands, uint64_t escapes,
                     uint64_t literals, const std::array<uint64_t, 4>& widths) {
    // Five uint32_t frame fields, four bytes each of command and offset padding,
    // and sixteen literal padding bytes. The global table is the dense-1 size.
    const uint64_t envelope = dense1::header + uint64_t(frames) * (20 + 4 + 4 + 16);
    uint64_t bytes = envelope + stride * commands + 2 * escapes + literals;
    for (unsigned width = stride; width <= 3; ++width) bytes += (width + 1 - stride) * widths[width];
    return bytes;
}

void census(const Bytes& raw, const Bytes& archive) {
    Bytes output(raw.size());
    if (!dense1::decode(archive.data(), archive.size(), output.data(), output.size()) || output != raw) {
        throw std::runtime_error("dense-1 round trip");
    }
    const auto* data = archive.data();
    const auto frames = read<uint32_t>(data + 20);
    std::array<uint64_t, 4> widths{};
    uint64_t total_commands = 0, total_offsets = 0, total_literals = 0;
    uint64_t escapes = 0, escaped_shapes_short = 0, short_matches = 0;
    size_t position = dense1::header;
    for (unsigned i = 0; i < frames; ++i) {
        const auto commands = read<uint32_t>(data + position + 4);
        const auto offsets = read<uint32_t>(data + position + 8);
        const auto literals = read<uint32_t>(data + position + 12);
        position += dense1::frame_header;
        const auto* start = data + position;
        const auto* p = start;
        uint64_t offset_sum = 0, literal_sum = 0;
        while (p < start + commands) {
            const unsigned code = *p++;
            uint16_t desc;
            if (code == dense1::escape) {
                desc = read<uint16_t>(p);
                p += 2;
                ++escapes;
            } else {
                desc = read<uint16_t>(data + 24 + 2 * code);
            }
            const auto item = dense1::entry(desc);
            const bool short_match = item.length >= 4 && item.length <= 32;
            short_matches += short_match;
            escaped_shapes_short += short_match && code == dense1::escape;
            ++widths[item.bytes];
            ++total_commands;
            offset_sum += item.bytes;
            literal_sum += item.literals;
        }
        if (p != start + commands || offset_sum != offsets || literal_sum != literals) {
            throw std::runtime_error("stream census mismatch");
        }
        total_offsets += offsets;
        total_literals += literals;
        position += size_t(commands) + offsets + literals + dense1::offset_pad + dense1::literal_pad;
    }
    const uint64_t original_bytes = dense1::header + uint64_t(frames) *
        (dense1::frame_header + dense1::offset_pad + dense1::literal_pad) +
        total_commands + 2 * escapes + total_offsets + total_literals;
    if (position != archive.size() || original_bytes != archive.size()) throw std::runtime_error("archive byte census");
    std::cout << "{\"input\":" << raw.size() << ",\"original\":" << archive.size()
              << ",\"frames\":" << frames << ",\"commands\":" << total_commands
              << ",\"literals\":" << total_literals << ",\"offsets\":" << total_offsets
              << ",\"escapes\":" << escapes << ",\"short_matches\":" << short_matches
              << ",\"escaped_shapes_short\":" << escaped_shapes_short << ",\"widths\":[";
    for (unsigned width = 0; width < widths.size(); ++width) std::cout << (width ? "," : "") << widths[width];
    std::cout << "],\"fixed2\":" << fixed_bytes(2, frames, total_commands, escapes, total_literals, widths)
              << ",\"fixed3\":" << fixed_bytes(3, frames, total_commands, escapes, total_literals, widths)
              << ",\"fixed3_no_escape_floor\":" << fixed_bytes(3, frames, total_commands, 0, total_literals, widths)
              << ",\"roundtrip\":true}\n";
}

} // namespace

int main(int argc, char** argv) {
    if (argc != 3) return 2;
    try {
        census(load(argv[1]), load(argv[2]));
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
