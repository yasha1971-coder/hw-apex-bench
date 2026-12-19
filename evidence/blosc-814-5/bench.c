#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <inttypes.h>
#include <limits.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include "blosc2.h"
#include "blosc2/filters-registry.h"

enum { ROUNDS = 5, OVERHEAD = 64, COMPRESS = 0, DECOMPRESS = 1, DIRECTIONS = 2 };
static const uint64_t warm_min_ns = UINT64_C(250000000);

typedef struct { uint64_t ns, calls; } Sample;
typedef struct {
    uint32_t blocks, memcpy_blocks, chunk_special_blocks, run_special_blocks, raw_blocks, encoded_blocks;
    unsigned chunk_special_type;
    uint32_t layouts[3], bytedelta, modes[6];
    uint8_t *block_tags;
} BlizzCounts;
typedef struct {
    const char *mode;
    int is_blizz, block_requested;
    blosc2_context *encoder, *decoder;
    uint8_t *chunk, *reference;
    int bytes;
    uint32_t block;
    Sample warm[DIRECTIONS], rounds[ROUNDS][DIRECTIONS];
    BlizzCounts counts;
} Lane;
typedef struct {
    int32_t n, typesize;
    int level, verify_only;
    uint8_t *input, *restored;
    uint64_t batch_min_ns;
} Bench;

static void require(int ok, const char *message) {
    if (!ok) {
        fprintf(stderr, "%s\n", message);
        exit(1);
    }
}

static long number(const char *text, long min, long max) {
    char *end = NULL;
    errno = 0;
    long value = strtol(text, &end, 10);
    require(errno == 0 && end != text && *end == '\0' && value >= min && value <= max,
            "invalid integer argument");
    return value;
}

static void *buffer(size_t size) {
    void *p = NULL;
    require(posix_memalign(&p, 64, size) == 0, "allocate aligned buffer");
    memset(p, 0, size);
    return p;
}

static uint32_t le32(const uint8_t *p) {
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

static uint64_t now(void) {
    struct timespec t;
    require(clock_gettime(CLOCK_MONOTONIC, &t) == 0, "monotonic clock");
    return (uint64_t)t.tv_sec * UINT64_C(1000000000) + (uint64_t)t.tv_nsec;
}

static int encode(const Bench *bench, const Lane *lane, uint8_t *chunk) {
    return blosc2_compress_ctx(lane->encoder, bench->input, bench->n, chunk, bench->n + OVERHEAD);
}

static int decode(const Bench *bench, const Lane *lane) {
    return blosc2_decompress_ctx(lane->decoder, lane->chunk, lane->bytes, bench->restored, bench->n);
}

/* Match the pinned v3.10.0 bench/bench_blizz.c block-tag inspection, with
   explicit handling of the extended header's whole-chunk special values. */
static BlizzCounts inspect_blizz(const Bench *bench, const Lane *lane) {
    const uint8_t *p = lane->reference;
    const uint32_t stored = (uint32_t)lane->bytes;
    const uint32_t raw = (uint32_t)bench->n;
    const uint32_t block = lane->block;
    BlizzCounts counts = {0};
    require(stored >= 32, "Blizz chunk lacks extended header");
    counts.blocks = (raw + block - 1) / block;
    counts.block_tags = malloc(counts.blocks);
    require(counts.block_tags != NULL, "Blizz tag allocation");
    if ((p[2] & 2) != 0) {
        counts.memcpy_blocks = counts.blocks;
        memset(counts.block_tags, 0x80, counts.blocks);
        return counts;
    }
    counts.chunk_special_type = (p[31] >> 4) & 7;
    if (counts.chunk_special_type != 0) {
        require(counts.chunk_special_type <= 4, "unknown Blosc special value");
        counts.chunk_special_blocks = counts.blocks;
        memset(counts.block_tags, 0x81, counts.blocks);
        return counts;
    }
    require((p[2] & 0x10) != 0, "Blizz chunk unexpectedly split");
    require(stored >= 32 + 4 * counts.blocks, "Blizz block offsets exceed chunk");
    for (uint32_t index = 0; index < counts.blocks; ++index) {
        const uint32_t block_raw = raw - index * block < block ? raw - index * block : block;
        const uint32_t offset = le32(p + 32 + 4 * index);
        require(offset >= 32 + 4 * counts.blocks && offset <= stored - 4, "invalid Blizz offset");
        const uint32_t packed = le32(p + offset);
        if (packed == 0 || packed > INT32_MAX) {
            ++counts.run_special_blocks;
            counts.block_tags[index] = 0x82;
            continue;
        }
        require(packed <= stored - offset - 4, "truncated Blizz block");
        if (packed == block_raw) {
            ++counts.raw_blocks;
            counts.block_tags[index] = 0x83;
            continue;
        }
        const unsigned tag = p[offset + 4];
        counts.block_tags[index] = (uint8_t)tag;
        const unsigned layout = tag & 3;
        const unsigned mode = tag >> 3;
        require(mode <= 5, "unknown Blizz block mode");
        ++counts.encoded_blocks;
        ++counts.modes[mode];
        if (mode == 5) {
            require(tag == 40 && bench->level <= 5, "unexpected NF12 tag");
            continue;
        }
        require(layout < 3, "unknown Blizz internal layout");
        ++counts.layouts[layout];
        if ((tag & 4) != 0) ++counts.bytedelta;
    }
    require(counts.raw_blocks + counts.run_special_blocks + counts.encoded_blocks == counts.blocks,
            "incomplete Blizz block inventory");
    return counts;
}

static void prepare(const Bench *bench, Lane *lane) {
    blosc2_cparams cp = BLOSC2_CPARAMS_DEFAULTS;
    blosc2_dparams dp = BLOSC2_DPARAMS_DEFAULTS;
    cp.clevel = (uint8_t)bench->level;
    cp.typesize = bench->typesize;
    cp.nthreads = dp.nthreads = 1;
    memset(cp.filters, 0, sizeof(cp.filters));
    memset(cp.filters_meta, 0, sizeof(cp.filters_meta));
    lane->is_blizz = strcmp(lane->mode, "blizz") == 0 || strcmp(lane->mode, "blizz:256k") == 0;
    if (lane->is_blizz) {
        cp.compcode = BLOSC_BLIZZ;
        cp.blocksize = strcmp(lane->mode, "blizz:256k") == 0 ? 256 * 1024 : 0;
    } else {
        char codec[16], block[16], filter[16], tail;
        require(sscanf(lane->mode, "%15[^:]:%15[^:]:%15[^:]%c", codec, block, filter, &tail) == 3,
                "expected CODEC:{auto|256k|1k}:{shuffle|delta}");
        require(strcmp(codec, "lz4") == 0 || strcmp(codec, "blosclz") == 0 || strcmp(codec, "zstd") == 0,
                "unknown codec");
        int code = blosc2_compname_to_compcode(codec);
        require(code >= 0 && code <= UINT8_MAX, "codec unavailable");
        cp.compcode = (uint8_t)code;
        if (strcmp(block, "auto") == 0) cp.blocksize = 0;
        else if (strcmp(block, "256k") == 0) cp.blocksize = 256 * 1024;
        else if (strcmp(block, "1k") == 0) cp.blocksize = 1024;
        else require(0, "unknown block size");
        if (strcmp(filter, "shuffle") == 0) {
            cp.filters[BLOSC2_MAX_FILTERS - 1] = bench->typesize == 1 ? BLOSC_NOFILTER : BLOSC_SHUFFLE;
        } else if (strcmp(filter, "delta") == 0) {
            cp.filters[BLOSC2_MAX_FILTERS - 2] = bench->typesize == 1 ? BLOSC_NOFILTER : BLOSC_SHUFFLE;
            cp.filters[BLOSC2_MAX_FILTERS - 1] = BLOSC_FILTER_BYTEDELTA;
            cp.filters_meta[BLOSC2_MAX_FILTERS - 1] = (uint8_t)bench->typesize;
        } else require(0, "unknown filter");
    }
    lane->block_requested = cp.blocksize;
    lane->encoder = blosc2_create_cctx(cp);
    lane->decoder = blosc2_create_dctx(dp);
    require(lane->encoder && lane->decoder, "context allocation failed");
    lane->chunk = buffer((size_t)bench->n + OVERHEAD);
    lane->bytes = encode(bench, lane, lane->chunk);
    if (lane->bytes < 16 || lane->bytes > bench->n + OVERHEAD) {
        fprintf(stderr, "%s compression returned %d\n", lane->mode, lane->bytes);
        exit(1);
    }
    lane->block = le32(lane->chunk + 8);
    require(le32(lane->chunk + 4) == (uint32_t)bench->n && le32(lane->chunk + 12) == (uint32_t)lane->bytes &&
            lane->block > 0 && lane->block <= (uint32_t)bench->n, "invalid chunk header");
    lane->reference = buffer((size_t)lane->bytes);
    memcpy(lane->reference, lane->chunk, (size_t)lane->bytes);
    require(encode(bench, lane, lane->chunk) == lane->bytes &&
            memcmp(lane->chunk, lane->reference, (size_t)lane->bytes) == 0, "nondeterministic compression");
    if (lane->is_blizz) lane->counts = inspect_blizz(bench, lane);
}

/* Each lane and each batch is checked outside its measured interval. */
static void verify_lane(const Bench *bench, const Lane *lane) {
    require(memcmp(lane->chunk, lane->reference, (size_t)lane->bytes) == 0, "compressed bytes changed");
    memset(bench->restored, 0xa5, (size_t)bench->n);
    require(decode(bench, lane) == bench->n &&
            memcmp(bench->input, bench->restored, (size_t)bench->n) == 0, "round trip differs");
}

static Sample time_batch(const Bench *bench, Lane *lane, int direction, uint64_t minimum) {
    verify_lane(bench, lane);
    const int expected = direction == COMPRESS ? lane->bytes : bench->n;
    const uint64_t start = now();
    uint64_t end, calls = 0;
    do {
        const int length = direction == COMPRESS ? encode(bench, lane, lane->chunk) : decode(bench, lane);
        require(length == expected, "timed length changed");
        ++calls;
        end = now();
    } while (end - start < minimum);
    if (direction == DECOMPRESS)
        require(memcmp(bench->input, bench->restored, (size_t)bench->n) == 0, "timed restoration differs");
    verify_lane(bench, lane);
    return (Sample){end - start, calls};
}

static void print_blizz(const BlizzCounts *c) {
    printf("{\"blocks\":%" PRIu32 ",\"memcpy_blocks\":%" PRIu32
           ",\"chunk_special_blocks\":%" PRIu32 ",\"chunk_special_type\":%u"
           ",\"run_special_blocks\":%" PRIu32 ",\"raw_blocks\":%" PRIu32 ",\"encoded_blocks\":%" PRIu32,
           c->blocks, c->memcpy_blocks, c->chunk_special_blocks, c->chunk_special_type,
           c->run_special_blocks, c->raw_blocks, c->encoded_blocks);
    printf(",\"layouts\":{\"none\":%" PRIu32 ",\"shuffle\":%" PRIu32 ",\"bitshuffle\":%" PRIu32
           "},\"bytedelta\":%" PRIu32 ",\"modes\":{\"extended_lz\":%" PRIu32 ",\"palette\":%" PRIu32
           ",\"sparse\":%" PRIu32 ",\"planes\":%" PRIu32 ",\"separated\":%" PRIu32 ",\"nf12\":%" PRIu32 "}",
           c->layouts[0], c->layouts[1], c->layouts[2], c->bytedelta,
           c->modes[0], c->modes[1], c->modes[2], c->modes[3], c->modes[4], c->modes[5]);
    printf(",\"block_tags\":[");
    for (uint32_t i = 0; i < c->blocks; ++i)
        printf("%s%u", i ? "," : "", (unsigned)c->block_tags[i]);
    printf("]}");
}

static void print_lane(const Bench *bench, const Lane *lane, int index) {
    printf("{\"mode\":\"%s\",\"index\":%d,\"stored_bytes\":%d,\"block_requested\":%d,\"actual_block\":%" PRIu32
           ",\"ratio\":%.12g,\"deterministic\":true,\"byte_equal\":true,\"warm_ns\":[%" PRIu64 ",%" PRIu64
           "],\"warm_calls\":[%" PRIu64 ",%" PRIu64 "],\"rounds\":[",
           lane->mode, index, lane->bytes, lane->block_requested, lane->block, (double)bench->n / lane->bytes,
           lane->warm[COMPRESS].ns, lane->warm[DECOMPRESS].ns,
           lane->warm[COMPRESS].calls, lane->warm[DECOMPRESS].calls);
    for (int i = 0; !bench->verify_only && i < ROUNDS; ++i) {
        const Sample c = lane->rounds[i][COMPRESS], d = lane->rounds[i][DECOMPRESS];
        printf("%s[%" PRIu64 ",%" PRIu64 ",%" PRIu64 ",%" PRIu64 "]", i ? "," : "", c.ns, c.calls, d.ns, d.calls);
    }
    printf("],\"blizz\":");
    if (lane->is_blizz) print_blizz(&lane->counts);
    else printf("null");
    printf("}");
}

int main(int argc, char **argv) {
    require(argc >= 5 && argc <= 36, "usage: bench INPUT TYPESIZE CLEVEL MODE [MODE ...]");
    Bench bench = {0};
    bench.typesize = (int32_t)number(argv[2], 1, 8);
    require(bench.typesize == 1 || bench.typesize == 2 || bench.typesize == 4 || bench.typesize == 8, "unsupported typesize");
    bench.level = (int)number(argv[3], 1, 9);
    const char *verify_env = getenv("BLIZZ_BENCH_VERIFY_ONLY");
    bench.verify_only = verify_env ? (int)number(verify_env, 0, 1) : 0;
    const char *batch_env = getenv("BLIZZ_BENCH_BATCH_MS");
    bench.batch_min_ns = (uint64_t)(batch_env ? number(batch_env, 20, 1000) : 20) * UINT64_C(1000000);
    FILE *file = fopen(argv[1], "rb");
    require(file != NULL && fseek(file, 0, SEEK_END) == 0, "open benchmark input");
    const long length = ftell(file);
    require(length >= 1024 && length <= 16 * 1024 * 1024 && length % bench.typesize == 0, "invalid input length");
    bench.n = (int32_t)length;
    bench.input = buffer((size_t)bench.n);
    bench.restored = buffer((size_t)bench.n);
    rewind(file);
    require(fread(bench.input, 1, (size_t)bench.n, file) == (size_t)bench.n && fclose(file) == 0, "read input");
    blosc2_init();
    require(blosc2_set_nthreads(1) >= 0, "single-thread setup failed");
    const int count = argc - 4;
    Lane *lanes = calloc((size_t)count, sizeof(*lanes));
    require(lanes != NULL, "lane allocation");
    for (int i = 0; i < count; ++i) {
        lanes[i].mode = argv[4 + i];
        prepare(&bench, &lanes[i]);
        verify_lane(&bench, &lanes[i]);
        for (int j = 0; j < i; ++j) {
            if (strcmp(lanes[i].mode, lanes[j].mode) == 0) {
                require(lanes[i].bytes == lanes[j].bytes &&
                        memcmp(lanes[i].reference, lanes[j].reference, (size_t)lanes[i].bytes) == 0,
                        "A/A contexts produced different archives");
            }
        }
    }
    for (int direction = 0; !bench.verify_only && direction < DIRECTIONS; ++direction) {
        for (int i = 0; i < count; ++i)
            lanes[i].warm[direction] = time_batch(&bench, &lanes[i], direction, warm_min_ns);
        for (int round = 0; round < ROUNDS; ++round) {
            for (int i = 0; i < count; ++i) {
                /* Reversed, rotated order. For A/A's two lanes this is AB BA AB BA AB. */
                const int offset = round % 2 ? count - i : i;
                Lane *lane = &lanes[(round + offset) % count];
                lane->rounds[round][direction] = time_batch(&bench, lane, direction, bench.batch_min_ns);
            }
        }
    }
    printf("{\"input_bytes\":%d,\"typesize\":%d,\"clevel\":%d,\"threads\":1,\"verify_only\":%s,\"warm_min_ns\":%" PRIu64
           ",\"batch_min_ns\":%" PRIu64 ",\"lanes\":[", bench.n, bench.typesize, bench.level, bench.verify_only ? "true" : "false", warm_min_ns, bench.batch_min_ns);
    for (int i = 0; i < count; ++i) {
        if (i) printf(",");
        print_lane(&bench, &lanes[i], i);
    }
    puts("]}");
    for (int i = 0; i < count; ++i) {
        blosc2_free_ctx(lanes[i].encoder);
        blosc2_free_ctx(lanes[i].decoder);
        free(lanes[i].chunk);
        free(lanes[i].reference);
        free(lanes[i].counts.block_tags);
    }
    free(lanes);
    free(bench.input);
    free(bench.restored);
    blosc2_destroy();
    return 0;
}
