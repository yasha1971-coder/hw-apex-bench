#include "explicit.h"

#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string_view>

namespace {

using dense1::Bytes;
using dense1::append;
using dense1::read;

void require(bool condition, const char* error) {
    if (!condition) throw std::runtime_error(error);
}

Bytes load(const char* path) {
    std::ifstream input(path, std::ios::binary | std::ios::ate);
    require(bool(input) && input.tellg() >= 0, "open input");
    Bytes bytes(static_cast<size_t>(input.tellg()));
    input.seekg(0);
    if (!bytes.empty()) require(bool(input.read(reinterpret_cast<char*>(bytes.data()), bytes.size())), "read input");
    return bytes;
}

void verify(const Bytes& raw, const Bytes& archive) {
    Bytes output(raw.size() + 128, 0xa7);
    auto* decoded = output.data() + 64;
    require(dense4::explicit_decode(archive.data(), archive.size(), decoded, raw.size()), "explicit decode failed");
    require(std::equal(raw.begin(), raw.end(), decoded), "explicit bytes differ");
    require(std::all_of(output.begin(), output.begin() + 64, [](uint8_t b) { return b == 0xa7; }) &&
            std::all_of(output.end() - 64, output.end(), [](uint8_t b) { return b == 0xa7; }), "output canary");
}

void write_frame(Bytes& out, unsigned size, const Bytes& commands, const uint8_t* escapes, unsigned escape_size,
                 const uint8_t* literals, unsigned literal_size) {
    append<uint32_t>(out, size);
    append<uint32_t>(out, commands.size());
    append<uint32_t>(out, escape_size);
    append<uint32_t>(out, literal_size);
    out.insert(out.end(), commands.begin(), commands.end());
    out.insert(out.end(), escapes, escapes + escape_size);
    out.insert(out.end(), literals, literals + literal_size);
    out.insert(out.end(), dense3::literal_pad, 0);
}

Bytes transcode(const Bytes& raw, const Bytes& fixed) {
    Bytes output(raw.size());
    const auto* data = fixed.data();
    require(dense3::decode(data, fixed.size(), output.data(), output.size()) && output == raw, "fixed2 round trip");
    Bytes explicit_wire(data, data + dense1::header);
    std::copy(std::begin(dense4::explicit_magic), std::end(dense4::explicit_magic), explicit_wire.begin());
    size_t offset = dense1::header;
    uint64_t commands_total = 0, repeats = 0;
    for (unsigned frame = 0; frame < read<uint32_t>(data + 20); ++frame) {
        const auto size = read<uint32_t>(data + offset);
        const auto commands = read<uint32_t>(data + offset + 4);
        const auto escapes = read<uint32_t>(data + offset + 8);
        const auto suffixes = read<uint32_t>(data + offset + 12);
        const auto literals = read<uint32_t>(data + offset + 16);
        offset += dense3::frame_header;
        const auto* command = data + offset;
        const auto* escape = command + commands + dense3::command_pad;
        const auto* extension = escape;
        const auto* suffix = escape + escapes;
        const auto* high = suffix;
        const auto* literal = suffix + suffixes + dense3::offset_pad;
        Bytes records;
        records.reserve(size_t(commands) * 2);
        unsigned last = 0;
        for (unsigned i = 0; i < commands; i += 2) {
            const unsigned code = command[i];
            uint16_t descriptor;
            if (code == dense1::escape) {
                descriptor = read<uint16_t>(extension);
                extension += 2;
            } else {
                descriptor = read<uint16_t>(data + 24 + 2 * code);
            }
            const auto entry = dense3::entry(descriptor);
            if (entry.explicit_distance) {
                last = ((unsigned(read<uint16_t>(high) & entry.high_mask) << 8) | command[i + 1]);
            } else if (entry.length) {
                ++repeats;
            }
            high += entry.high;
            append<uint32_t>(records, code | ((entry.length ? last : 0) << 8));
            ++commands_total;
        }
        require(extension == escape + escapes && high == suffix + suffixes, "unexpected input stream length");
        write_frame(explicit_wire, size, records, escape, escapes, literal, literals);
        offset += size_t(commands) + escapes + suffixes + literals + dense3::command_pad + dense3::offset_pad + dense3::literal_pad;
    }
    require(offset == fixed.size(), "bad input end");
    verify(raw, explicit_wire);
    std::cout << "{\"bytes\":" << explicit_wire.size() << ",\"commands\":" << commands_total
              << ",\"repeats_resolved\":" << repeats << ",\"byte_equal\":true}\n";
    return explicit_wire;
}

void edge_test() {
    constexpr unsigned window = 16u << 20;
    Bytes archive(std::begin(dense4::explicit_magic), std::end(dense4::explicit_magic));
    append<uint64_t>(archive, 0);
    append<uint32_t>(archive, window);
    append<uint32_t>(archive, 0);
    append<uint16_t>(archive, dense1::descriptor(15, 0, 0));
    append<uint16_t>(archive, dense1::descriptor(15, 32, 1));
    archive.resize(dense1::header);
    verify({}, archive);
    constexpr unsigned initial = 60, direct = 16;
    const Bytes raw(initial + direct * 47 + 64, 0x5b);
    const uint64_t raw_size = raw.size();
    const uint32_t frames = 1;
    std::memcpy(archive.data() + 8, &raw_size, sizeof(raw_size));
    std::memcpy(archive.data() + 20, &frames, sizeof(frames));
    Bytes controls(initial / 15 * 4, 0), extension, literals(initial + direct * 15, 0x5b);
    for (unsigned i = 0; i < direct; ++i) append<uint32_t>(controls, 1u | ((32u + i % 2) << 8));
    append<uint32_t>(controls, 255);
    append<uint16_t>(extension, dense1::descriptor(0, 64, 1));
    write_frame(archive, raw.size(), controls, extension.data(), extension.size(), literals.data(), literals.size());
    verify(raw, archive);
    Bytes decoded(raw.size());
    for (const size_t cut : {size_t(0), size_t(dense1::header - 1), archive.size() - 1}) {
        require(!dense4::explicit_decode(archive.data(), cut, decoded.data(), decoded.size()), "truncation accepted");
    }
    archive[dense1::header + dense4::explicit_header + initial / 15 * 4 + 3] = 255;
    require(!dense4::explicit_decode(archive.data(), archive.size(), decoded.data(), decoded.size()), "bad source accepted");
    std::cout << "empty, guarded quartets, long overlapping escape, truncations and invalid history: PASS\n";
}

} // namespace

int main(int argc, char** argv) {
    try {
        if (argc == 2 && std::string_view(argv[1]) == "--edges") {
            edge_test();
            return 0;
        }
        if (argc != 4) return 2;
        const auto result = transcode(load(argv[1]), load(argv[2]));
        std::ofstream file(argv[3], std::ios::binary);
        require(bool(file.write(reinterpret_cast<const char*>(result.data()), result.size())), "write archive");
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
