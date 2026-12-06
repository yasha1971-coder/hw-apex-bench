#include "resident_context.h"
#include "blaris.h"

#include <stdlib.h>

typedef struct {
    struct Decoder decoder;
    struct Checkpoint checkpoint;
} State;

unsigned hc_abi(void) { return 2; }
const char *hc_version(void) { return BLARIS_PIN; }
uint64_t hc_size(void *ctx) { return ((State *)ctx)->decoder.uncompressed_size; }
void hc_close(void *ctx) { free(ctx); }

void *hc_open(const void *archive, size_t bytes, const char *sidecar, uint64_t expected) {
    (void)sidecar;
    if (!archive || bytes < sizeof(struct Header) || bytes > UINT32_MAX ||
        (uintptr_t)archive % _Alignof(uint32_t) != 0) {
        return NULL;
    }

    State *state = calloc(1, sizeof(*state));
    if (!state) return NULL;
    if (blaris_init(archive, (uint32_t)bytes, &state->decoder) != 0 ||
        (expected != UINT64_MAX && expected != state->decoder.uncompressed_size)) {
        free(state);
        return NULL;
    }
    return state;
}

int64_t hc_region(void *ctx, uint64_t offset, void *dst, size_t length) {
    State *state = ctx;
    if (!state || !hc_bounds(hc_size(state), offset, length)) return -1;
    if (!length) return 0;
    if (!dst || blaris_decompress(&state->decoder, (uint32_t)offset, dst, (uint32_t)length,
                                  &state->checkpoint) != 0) return -1;
    return (int64_t)length;
}

int64_t hc_decode(void *ctx, void *dst, size_t capacity) {
    State *state = ctx;
    if (!state || capacity < hc_size(state)) return -1;
    uint32_t length = state->decoder.uncompressed_size;
    if (!length) return 0;
    struct Checkpoint checkpoint = {0};
    if (!dst || blaris_decompress(&state->decoder, 0, dst, length, &checkpoint) != 0) return -1;
    return length;
}
