#include "v4.h"

#include <algorithm>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>

namespace v4 = fast2_v4;
using Bytes = std::vector<uint8_t>;

namespace {

constexpr size_t v3_header = 68;

void require(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

Bytes read_file(const char* path) {
    Bytes bytes(std::filesystem::file_size(path));
    std::ifstream stream(path, std::ios::binary);
    require(bool(stream.read(reinterpret_cast<char*>(bytes.data()), bytes.size())), "read v3 archive");
    return bytes;
}

void write_file(const char* path, const Bytes& bytes) {
    std::ofstream stream(path, std::ios::binary);
    require(bool(stream.write(reinterpret_cast<const char*>(bytes.data()), bytes.size())), "write v4 archive");
}

void write_little(Bytes& bytes, uint64_t value, size_t width) {
    for (size_t i = 0; i < width; ++i) bytes.push_back(uint8_t(value >> (8 * i)));
}

void append(Bytes& dst, const Bytes& src) { dst.insert(dst.end(), src.begin(), src.end()); }

struct Token { unsigned ll, ml, source; };

struct Parse {
    std::vector<Token> tokens;
    Bytes literals;
    size_t decoded;
    unsigned tail;
};

Parse read_block(const uint8_t* src, size_t stored, size_t decoded, unsigned minimum_match) {
    require(stored >= 12 + 64, "short v3 block");
    const unsigned count = v4::little<uint32_t>(src);
    const unsigned extensions = v4::little<uint32_t>(src + 4);
    const unsigned tail = v4::little<uint32_t>(src + 8);
    const size_t fixed = 12 + 4ull * count + extensions + 64;
    require(count <= decoded && fixed <= stored && tail <= decoded, "v3 block layout");
    const uint8_t* extra = src + 12 + 4ull * count;
    const uint8_t* literal = extra + extensions;
    Parse block{{}, Bytes(literal, src + stored - 64), decoded, tail};
    require(block.literals.size() <= decoded, "v3 literal stream size");
    block.tokens.reserve(count);

    size_t position = 0, literal_bytes = 0;
    for (unsigned i = 0; i < count; ++i) {
        const auto word = v4::little<uint32_t>(src + 12 + 4ull * i);
        unsigned ll = word & 63;
        if (ll == 63) {
            unsigned byte;
            do {
                require(extra < literal, "missing v3 literal extension");
                byte = *extra++;
                ll += byte;
                require(ll <= decoded, "v3 extended literal length");
            } while (byte == 255);
        }
        const unsigned ml = ((word >> 6) & 63) + minimum_match;
        const unsigned distance = (word >> 12) + v4::minimum_distance;
        require(ll <= decoded - position && ll <= block.literals.size() - literal_bytes, "v3 literal bounds");
        position += ll;
        literal_bytes += ll;
        require(ml <= v4::copy_bytes && ml <= decoded - position && distance <= position, "v3 capped match bounds");
        block.tokens.push_back({ll, ml, unsigned(position - distance)});
        position += ml;
    }
    require(extra == literal && tail == decoded - position && tail == block.literals.size() - literal_bytes,
            "v3 literal tail");
    return block;
}

Bytes write_block(const Parse& block, uint64_t& escaped) {
    Bytes commands, extended, offsets, encoded;
    size_t position = 0, hot = 0;
    for (const auto& token : block.tokens) {
        commands.push_back(uint8_t((std::min(7u, token.ll) << 5) | (token.ml - 1)));
        if (token.ll >= 7) write_little(extended, token.ll, 3);
        write_little(offsets, token.source, 3);
        position += token.ll;
        if (v4::copy_bytes <= block.decoded - position) ++hot;
        position += token.ml;
    }
    const auto extensions = extended.size() / 3;
    escaped += extensions;
    write_little(encoded, block.tokens.size(), 4);
    write_little(encoded, hot, 4);
    write_little(encoded, extensions, 4);
    write_little(encoded, block.literals.size(), 4);
    append(encoded, commands);
    append(encoded, extended);
    append(encoded, offsets);
    encoded.push_back(0);
    append(encoded, block.literals);
    encoded.insert(encoded.end(), v4::copy_bytes, 0);
    return encoded;
}

void compare_parse(const Parse& before, const v4::Block& after) {
    require(before.tokens.size() == after.commands_count && before.tail == after.tail_count &&
            before.literals.size() == after.literal_count &&
            std::equal(before.literals.begin(), before.literals.end(), after.literals), "literal or command stream changed");
    uint32_t escapes = 0;
    for (size_t i = 0; i < before.tokens.size(); ++i) {
        const auto& token = before.tokens[i];
        const unsigned command = after.commands[i];
        unsigned ll = command >> 5;
        if (ll == 7) ll = v4::offset24(after.extended + 3 * escapes++);
        require(ll == token.ll && (command & 31) + 1 == token.ml &&
                v4::offset24(after.offsets + 3 * i) == token.source, "v4 match parse changed");
    }
    require(escapes == after.extended_count, "v4 extension count");
}

}  // namespace

int main(int argc, char** argv) try {
    require(argc == 3, "usage: transcode CAPPED_V3 V4");
    const auto old = read_file(argv[1]);
    require(old.size() >= v3_header && std::memcmp(old.data(), "ACEPX2\0\0", 8) == 0 &&
            v4::little<uint32_t>(old.data() + 8) == 3, "not a v3 archive");
    const uint64_t decoded = v4::little<uint64_t>(old.data() + 12);
    const unsigned granularity = v4::little<uint32_t>(old.data() + 20);
    const unsigned count = v4::little<uint32_t>(old.data() + 24);
    const unsigned minimum_match = v4::little<uint32_t>(old.data() + 40);
    require(decoded && granularity && granularity <= (1u << 20) && minimum_match >= 4 && minimum_match <= 32 &&
            count == 1 + (decoded - 1) / granularity, "unsupported v3 grid");
    const size_t payload = v3_header + 8ull * (uint64_t(count) + 1);
    require(payload <= old.size(), "v3 directory length");
    const uint8_t* table = old.data() + v3_header;
    require(v4::little<uint64_t>(table) == 0 && v4::little<uint64_t>(table + 8ull * count) == old.size() - payload,
            "v3 directory coverage");

    Bytes new_archive(v4::magic, v4::magic + sizeof(v4::magic));
    write_little(new_archive, decoded, 8);
    write_little(new_archive, granularity, 4);
    write_little(new_archive, count, 4);
    write_little(new_archive, v4::little<uint64_t>(old.data() + 28), 8);
    Bytes body;
    uint64_t tokens = 0, escaped = 0;
    auto load_block = [&](unsigned i) {
        const uint64_t start = v4::little<uint64_t>(table + 8ull * i);
        const uint64_t end = v4::little<uint64_t>(table + 8ull * (i + 1));
        require(start < end && end <= old.size() - payload, "v3 block offsets");
        return read_block(old.data() + payload + start, end - start,
                          std::min<uint64_t>(granularity, decoded - uint64_t(i) * granularity), minimum_match);
    };
    for (unsigned i = 0; i < count; ++i) {
        write_little(new_archive, body.size(), 8);
        const auto block = load_block(i);
        tokens += block.tokens.size();
        append(body, write_block(block, escaped));
    }
    write_little(new_archive, body.size(), 8);
    append(new_archive, body);
    const v4::Archive verified(new_archive.data(), new_archive.size(), decoded);
    for (unsigned i = 0; i < count; ++i) compare_parse(load_block(i), verified.blocks()[i]);
    write_file(argv[2], new_archive);
    std::cout << "{\"decoded\":" << decoded << ",\"stored\":" << new_archive.size() << ",\"tokens\":" << tokens
              << ",\"long_literals\":" << escaped << ",\"blocks\":" << count << ",\"same_parse\":true}\n";
    return 0;
} catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 1;
}
