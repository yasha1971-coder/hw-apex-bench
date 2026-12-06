#ifndef NBD1_ARCHIVE_H
#define NBD1_ARCHIVE_H

#include <stddef.h>
#include <stdint.h>

#define AXN_MAGIC "AXNBD1\0\0"
enum { AXN_HEADER_BYTES = 32, AXN_ENTRY_BYTES = 16, AXN_LEVEL = 12 };

static inline uint32_t axn_load32(const unsigned char *p) {
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 |
           (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

static inline uint64_t axn_load64(const unsigned char *p) {
    return axn_load32(p) | (uint64_t)axn_load32(p + 4) << 32;
}

static inline void axn_store32(unsigned char *p, uint32_t value) {
    for (unsigned i = 0; i < 4; ++i) p[i] = (unsigned char)(value >> (8 * i));
}

static inline void axn_store64(unsigned char *p, uint64_t value) {
    axn_store32(p, (uint32_t)value);
    axn_store32(p + 4, (uint32_t)(value >> 32));
}

static inline int axn_block_size_ok(uint32_t size) {
    return size == 65536 || size == 1048576;
}

static inline uint64_t axn_count(uint64_t bytes, uint32_t block) {
    return (bytes - 1) / block + 1;
}

static inline size_t axn_padding(uint64_t offset) {
    return (size_t)((8 - offset % 8) % 8);
}

#endif
