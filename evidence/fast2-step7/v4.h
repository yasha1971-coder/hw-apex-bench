#ifndef FAST2_V4_H
#define FAST2_V4_H

#include <cstddef>
#include <cstdint>
#include <cstring>
#include <vector>

namespace fast2_v4 {

constexpr char magic[8] = {'F', '2', 'V', '4', 'B', 'L', 'K', '\0'};
constexpr size_t header_bytes = 32;
constexpr size_t block_header_bytes = 16;
constexpr size_t copy_bytes = 32;
constexpr unsigned minimum_distance = 64;

template<class Integer>
Integer little(const uint8_t* ptr) {
    Integer value = 0;
    for (size_t i = 0; i < sizeof(Integer); ++i) value |= Integer(ptr[i]) << (8 * i);
    return value;
}

inline uint32_t offset24(const uint8_t* ptr) {
    // A fourth byte is present within the encoded block. This prototype targets little-endian x86.
    uint32_t word;
    std::memcpy(&word, ptr, sizeof(word));
    return word & 0x00ffffffu;
}

struct Block {
    const uint8_t* commands;
    const uint8_t* extended;
    const uint8_t* offsets;
    const uint8_t* literals;
    size_t decoded;
    uint32_t commands_count;
    uint32_t hot_count;
    uint32_t extended_count;
    uint32_t literal_count;
    uint32_t tail_count;
};

// A zero-copy view over an immutable, structurally verified archive.
class Archive {
public:
    explicit Archive(const uint8_t* input, size_t bytes, size_t expected);
    void decode(uint8_t* output) const;
    const std::vector<Block>& blocks() const { return blocks_; }

private:
    std::vector<Block> blocks_;
};

}  // namespace fast2_v4
#endif
