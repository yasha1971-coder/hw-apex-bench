#ifndef NBD1_STEP2_READER_H
#define NBD1_STEP2_READER_H

#include <stddef.h>
#include <stdint.h>
#include <time.h>

enum { BLOCK = 65536, PAD = 64 };

typedef struct {
    uint64_t offset, request, lookup, allocate, decode, verify, copy;
    uint32_t count, allocations;
} Phases;

static inline uint64_t now_ns(void) {
    struct timespec time;
    clock_gettime(CLOCK_MONOTONIC, &time);
    return (uint64_t)time.tv_sec * 1000000000 + time.tv_nsec;
}

#ifdef __cplusplus
extern "C" {
#endif

void *ace_index(size_t count);
void ace_index_free(void *index);
int ace_prepare(void *index, size_t i, const uint8_t *src, size_t size, size_t raw);
void *ace_worker(void *index);
void ace_worker_free(void *worker);
int ace_read_block(const void *index, void *worker, size_t i, uint8_t *block, Phases *phases);
int ace_read_legacy(const uint8_t *src, size_t size, uint8_t *output,
                    size_t within, size_t count, Phases *phases);

#ifdef __cplusplus
}
#endif
#endif
