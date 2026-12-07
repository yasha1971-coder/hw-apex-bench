#include <stdio.h>
#include <stdlib.h>
#include <zstd_seekable.h>

enum { BLOCK = 65536 };

static void check(size_t status) {
    if (ZSTD_isError(status)) {
        fprintf(stderr, "%s\n", ZSTD_getErrorName(status));
        exit(EXIT_FAILURE);
    }
}

int main(int argc, char **argv) {
    if (argc != 4) return EXIT_FAILURE;
    int level = atoi(argv[3]);
    if (level != 3 && level != 19) return EXIT_FAILURE;
    FILE *input = fopen(argv[1], "rb");
    FILE *output = fopen(argv[2], "wbx");
    ZSTD_CCtx *ctx = ZSTD_createCCtx();
    /* Each standard zstd frame carries its own checksum. The index need not duplicate it. */
    ZSTD_frameLog *index = ZSTD_seekable_createFrameLog(0);
    size_t capacity = ZSTD_compressBound(BLOCK);
    unsigned char raw[BLOCK];
    unsigned char *packed = malloc(capacity);
    if (!input || !output || !ctx || !index || !packed) return EXIT_FAILURE;
    check(ZSTD_CCtx_setParameter(ctx, ZSTD_c_compressionLevel, level));
    check(ZSTD_CCtx_setParameter(ctx, ZSTD_c_checksumFlag, 1));
    size_t length;
    while ((length = fread(raw, 1, sizeof(raw), input))) {
        size_t size = ZSTD_compress2(ctx, packed, capacity, raw, length);
        check(size);
        check(ZSTD_seekable_logFrame(index, size, length, 0));
        if (fwrite(packed, 1, size, output) != size) return EXIT_FAILURE;
    }
    if (ferror(input)) return EXIT_FAILURE;
    size_t remaining;
    do {
        ZSTD_outBuffer chunk = {packed, capacity, 0};
        remaining = ZSTD_seekable_writeSeekTable(index, &chunk);
        check(remaining);
        if (fwrite(packed, 1, chunk.pos, output) != chunk.pos) return EXIT_FAILURE;
    } while (remaining);
    ZSTD_seekable_freeFrameLog(index);
    ZSTD_freeCCtx(ctx);
    free(packed);
    fclose(input);
    return fclose(output) ? EXIT_FAILURE : EXIT_SUCCESS;
}
