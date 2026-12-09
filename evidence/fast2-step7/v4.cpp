#include "v4.h"

#include <algorithm>
#include <stdexcept>

namespace fast2_v4 {
namespace {

void require(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

uint32_t literal_length(unsigned command, const uint8_t*& extended) {
    const unsigned count = command >> 5;
    if (count != 7) return count;
    const uint32_t length = offset24(extended);
    extended += 3;
    return length;
}

inline void copy32(uint8_t* dst, const uint8_t* src) {
    std::memcpy(dst, src, copy_bytes);
}

void decode_block(const Block& block, uint8_t* base) {
    const uint8_t* literals = block.literals;
    const uint8_t* extended = block.extended;
    const uint8_t* references = block.offsets;
    uint8_t* dst = base;
    uint32_t i = 0;

    for (; i < block.hot_count; ++i) {
        const unsigned command = block.commands[i];
        unsigned ll = command >> 5;
        if (ll == 7) {
            ll = offset24(extended);
            extended += 3;
            unsigned remaining = ll;
            while (remaining > copy_bytes) {
                copy32(dst, literals);
                literals += copy_bytes;
                dst += copy_bytes;
                remaining -= copy_bytes;
            }
            ll = remaining;
        }
        copy32(dst, literals);
        dst += ll;
        literals += ll;
        copy32(dst, base + offset24(references));
        references += 3;
        dst += (command & 31) + 1;
    }

    // This suffix is bounded by the logical output, including its final byte.
    for (; i < block.commands_count; ++i) {
        const unsigned command = block.commands[i];
        const unsigned ll = literal_length(command, extended);
        const unsigned ml = (command & 31) + 1;
        std::memcpy(dst, literals, ll);
        dst += ll;
        literals += ll;
        std::memcpy(dst, base + offset24(references), ml);
        references += 3;
        dst += ml;
    }
    std::memcpy(dst, literals, block.tail_count);
}

Block open_block(const uint8_t* input, size_t stored, size_t decoded) {
    require(stored >= block_header_bytes + 1 + copy_bytes, "short v4 block");
    Block block{};
    block.decoded = decoded;
    block.commands_count = little<uint32_t>(input);
    block.hot_count = little<uint32_t>(input + 4);
    block.extended_count = little<uint32_t>(input + 8);
    block.literal_count = little<uint32_t>(input + 12);
    require(block.commands_count <= decoded && block.hot_count <= block.commands_count &&
            block.extended_count <= block.commands_count && block.literal_count <= decoded,
            "v4 block stream count");
    require(block_header_bytes + 4ull * block.commands_count + 3ull * block.extended_count + 1 +
            block.literal_count + copy_bytes == stored, "v4 block size");

    block.commands = input + block_header_bytes;
    block.extended = block.commands + block.commands_count;
    block.offsets = block.extended + 3 * block.extended_count;
    block.literals = block.offsets + 3 * block.commands_count + 1;
    size_t produced = 0, literal_bytes = 0;
    uint32_t used_extensions = 0, expected_hot = 0;
    const uint8_t* extended = block.extended;
    for (uint32_t i = 0; i < block.commands_count; ++i) {
        const unsigned command = block.commands[i];
        if ((command >> 5) == 7) {
            require(used_extensions++ < block.extended_count, "missing v4 literal length");
            require(offset24(extended) >= 7, "noncanonical v4 literal length");
        }
        const unsigned ll = literal_length(command, extended);
        const unsigned ml = (command & 31) + 1;
        require(ll <= block.literal_count - literal_bytes && ll <= decoded - produced,
                "v4 literal bounds");
        produced += ll;
        literal_bytes += ll;
        const unsigned source = offset24(block.offsets + 3 * i);
        require(ml >= 4 && ml <= decoded - produced && source + minimum_distance <= produced,
                "v4 match bounds");
        if (copy_bytes <= decoded - produced) ++expected_hot;
        produced += ml;
    }
    require(used_extensions == block.extended_count && expected_hot == block.hot_count &&
            block.literal_count - literal_bytes == decoded - produced, "v4 tail or hot count");
    block.tail_count = block.literal_count - literal_bytes;
    return block;
}

}  // namespace

Archive::Archive(const uint8_t* input, size_t bytes, size_t expected) {
    require(bytes >= header_bytes && std::memcmp(input, magic, sizeof(magic)) == 0 &&
            little<uint64_t>(input + 8) == expected, "v4 archive header");
    const unsigned granularity = little<uint32_t>(input + 16);
    const unsigned count = little<uint32_t>(input + 20);
    require(granularity && granularity <= (1u << 20) && expected &&
            count == 1 + (expected - 1) / granularity, "v4 archive grid");
    const size_t directory = 8ull * (uint64_t(count) + 1);
    require(directory <= bytes - header_bytes, "v4 archive directory");
    const uint8_t* table = input + header_bytes;
    const uint8_t* body = table + directory;
    require(little<uint64_t>(table) == 0 && little<uint64_t>(table + 8ull * count) == bytes - header_bytes - directory,
            "v4 archive coverage");
    blocks_.reserve(count);
    for (unsigned i = 0; i < count; ++i) {
        const uint64_t begin = little<uint64_t>(table + 8ull * i);
        const uint64_t end = little<uint64_t>(table + 8ull * (i + 1));
        require(begin < end && end <= bytes - header_bytes - directory, "invalid v4 block offsets");
        blocks_.push_back(open_block(body + begin, end - begin, std::min<size_t>(granularity, expected - size_t(i) * granularity)));
    }
}

void Archive::decode(uint8_t* output) const {
    for (const Block& block : blocks_) {
        decode_block(block, output);
        output += block.decoded;
    }
}

}  // namespace fast2_v4
