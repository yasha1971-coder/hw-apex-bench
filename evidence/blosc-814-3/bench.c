#define main original_blosc814_main
#include "../blosc-814/bench.c"
#undef main

#include "blosc2.h"
#include "blosc2/filters-registry.h"

enum { V1_SHUFFLE, V2_SHUFFLE, V2_BYTEDELTA };
enum { COMPRESS, DECOMPRESS, DIRECTIONS };

typedef struct {
    blosc2_context *(*create_cctx)(blosc2_cparams);
    blosc2_context *(*create_dctx)(blosc2_dparams);
    void (*free_ctx)(blosc2_context *);
    int (*compress_ctx)(blosc2_context *, const void *, int32_t, void *, int32_t);
    int (*decompress_ctx)(blosc2_context *, const void *, int32_t, void *, int32_t);
    int (*codec_id)(const char *);
} ContextApi;

typedef struct {
    int kind;
    blosc2_context *encoder, *decoder;
    uint8_t *chunk;
    int bytes;
    uint32_t block;
    Sample warm[DIRECTIONS], rounds[ROUNDS][DIRECTIONS];
} Point;

typedef struct {
    Api v1;
    ContextApi v2;
    size_t size, typesize;
    int level;
    uint8_t *input, *restored;
} Bench;

static int encode(const Bench *bench, const Point *point, uint8_t *chunk) {
    const size_t n = bench->size;
    if (point->kind == V1_SHUFFLE)
        return bench->v1.compress(bench->level, BLOSC_SHUFFLE, bench->typesize, n, bench->input, chunk, n + OVERHEAD);
    return bench->v2.compress_ctx(point->encoder, bench->input, (int32_t)n, chunk, (int32_t)(n + OVERHEAD));
}

static int decode(const Bench *bench, const Point *point) {
    if (point->kind == V1_SHUFFLE)
        return bench->v1.decompress(point->chunk, bench->restored, bench->size);
    return bench->v2.decompress_ctx(point->decoder, point->chunk, point->bytes, bench->restored, (int32_t)bench->size);
}

static void verify_decode(const Bench *bench, const Point *point) {
    memset(bench->restored, 0xa5, bench->size);
    require(decode(bench, point) == (int)bench->size && memcmp(bench->input, bench->restored, bench->size) == 0,
            "restore differs");
}

static void prepare(const Bench *bench, Point *point, const char *codec, int block, uint8_t *second) {
    const size_t n = bench->size;
    if (point->kind != V1_SHUFFLE) {
        blosc2_cparams c = BLOSC2_CPARAMS_DEFAULTS;
        blosc2_dparams d = BLOSC2_DPARAMS_DEFAULTS;
        int code = bench->v2.codec_id(codec);
        require(code >= 0 && code <= UINT8_MAX, "v2 codec");
        c.compcode = (uint8_t)code;
        c.clevel = (uint8_t)bench->level;
        c.typesize = (int32_t)bench->typesize;
        c.blocksize = block;
        c.nthreads = d.nthreads = 1;
        memset(c.filters, 0, sizeof(c.filters));
        memset(c.filters_meta, 0, sizeof(c.filters_meta));
        const uint8_t shuffle = bench->typesize == 1 ? BLOSC_NOFILTER : BLOSC_SHUFFLE;
        c.filters[BLOSC2_MAX_FILTERS - 1] = shuffle;
        if (point->kind == V2_BYTEDELTA) {
            c.filters[BLOSC2_MAX_FILTERS - 2] = shuffle;
            c.filters[BLOSC2_MAX_FILTERS - 1] = BLOSC_FILTER_BYTEDELTA;
            c.filters_meta[BLOSC2_MAX_FILTERS - 1] = (uint8_t)bench->typesize;
        }
        point->encoder = bench->v2.create_cctx(c);
        point->decoder = bench->v2.create_dctx(d);
        require(point->encoder && point->decoder, "v2 context allocation");
    }
    point->chunk = buffer(n + OVERHEAD);
    point->bytes = encode(bench, point, point->chunk);
    if (point->bytes < 16 || (size_t)point->bytes > n + OVERHEAD) {
        fprintf(stderr, "lane %d compression returned %d for %s level %d typesize %zu block %d\n",
                point->kind, point->bytes, codec, bench->level, bench->typesize, block);
        exit(1);
    }
    point->block = le32(point->chunk + 8);
    require(le32(point->chunk + 4) == n && le32(point->chunk + 12) == (uint32_t)point->bytes &&
            point->block > 0 && point->block <= n, "chunk header");
    require(encode(bench, point, second) == point->bytes && memcmp(point->chunk, second, point->bytes) == 0,
            "repeat compression differs");
    verify_decode(bench, point);
}

static Sample time_batch(const Bench *bench, Point *point, int direction, uint64_t minimum) {
    const int expected = direction == COMPRESS ? point->bytes : (int)bench->size;
    const uint64_t start = now();
    uint64_t end, calls = 0;
    do {
        const int size = direction == COMPRESS ? encode(bench, point, point->chunk) : decode(bench, point);
        require(size == expected, "timed length changed");
        ++calls;
        end = now();
    } while (end - start < minimum);
    return (Sample){end - start, calls};
}

static void print_point(const Point *point, int verify) {
    printf("{\"kind\":%d,\"bytes\":%d,\"block\":%" PRIu32 ",\"warm_ns\":[%" PRIu64 ",%" PRIu64 "],\"rounds\":[",
           point->kind, point->bytes, point->block, point->warm[COMPRESS].ns, point->warm[DECOMPRESS].ns);
    for (int i = 0; !verify && i < ROUNDS; ++i) {
        const Sample c = point->rounds[i][COMPRESS], d = point->rounds[i][DECOMPRESS];
        printf("%s[%" PRIu64 ",%" PRIu64 ",%" PRIu64 ",%" PRIu64 "]", i ? "," : "", c.ns, c.calls, d.ns, d.calls);
    }
    printf("]}");
}

int main(int argc, char **argv) {
    require(argc == 9, "usage: bench LIB1 LIB2 INPUT TYPESIZE LEVEL CODEC BLOCK verify|run|aa-v1|aa-v2|aa-delta");
    const char *codec = argv[6], *mode = argv[8];
    const size_t typesize = strtoul(argv[4], NULL, 10);
    const int level = (int)strtol(argv[5], NULL, 10), block = (int)strtol(argv[7], NULL, 10);
    const int verify = strcmp(mode, "verify") == 0;
    int aa_kind = -1;
    if (strcmp(mode, "aa-v1") == 0) aa_kind = V1_SHUFFLE;
    if (strcmp(mode, "aa-v2") == 0) aa_kind = V2_SHUFFLE;
    if (strcmp(mode, "aa-delta") == 0) aa_kind = V2_BYTEDELTA;
    require(verify || aa_kind >= 0 || strcmp(mode, "run") == 0, "unknown mode");
    require(typesize == 1 || typesize == 2 || typesize == 4 || typesize == 8, "unsupported typesize");

    FILE *file = fopen(argv[3], "rb");
    require(file && fseek(file, 0, SEEK_END) == 0, "open input");
    const long length = ftell(file);
    require(length >= 1024 && length <= 16 * 1024 * 1024 && (size_t)length % typesize == 0, "input length");
    const size_t n = (size_t)length;
    Bench bench = {.v1 = load(argv[1], 0), .size = n, .typesize = typesize, .level = level,
                   .input = buffer(n), .restored = buffer(n)};
    Api v2 = load(argv[2], 1);
    bench.v2 = (ContextApi){
        .create_cctx = symbol(v2.handle, "blosc2_create_cctx"),
        .create_dctx = symbol(v2.handle, "blosc2_create_dctx"),
        .free_ctx = symbol(v2.handle, "blosc2_free_ctx"),
        .compress_ctx = symbol(v2.handle, "blosc2_compress_ctx"),
        .decompress_ctx = symbol(v2.handle, "blosc2_decompress_ctx"),
        .codec_id = symbol(v2.handle, "blosc2_compname_to_compcode"),
    };
    require(bench.v1.compressor(codec) >= 0, "v1 codec");
    bench.v1.blocksize(strcmp(codec, "zstd") != 0 ? (size_t)block / typesize : (size_t)block);
    rewind(file);
    require(fread(bench.input, 1, n, file) == n && fclose(file) == 0, "read input");
    uint8_t *second = buffer(n + OVERHEAD);
    Point points[3] = {{.kind = V1_SHUFFLE}, {.kind = V2_SHUFFLE}, {.kind = V2_BYTEDELTA}};
    const int count = aa_kind < 0 ? 3 : 2;
    for (int i = 0; i < count; ++i) {
        if (aa_kind >= 0) points[i].kind = aa_kind;
        prepare(&bench, &points[i], codec, block, second);
    }
    free(second);
    if (!verify) {
        for (int direction = 0; direction < DIRECTIONS; ++direction) {
            for (int i = 0; i < count; ++i) points[i].warm[direction] = time_batch(&bench, &points[i], direction, 250000000);
            for (int round = 0; round < ROUNDS; ++round) {
                for (int i = 0; i < count; ++i) {
                    const int offset = round % 2 ? count - i : i;
                    Point *point = &points[(round + offset) % count];
                    point->rounds[round][direction] = time_batch(&bench, point, direction, 20000000);
                }
            }
        }
        for (int i = 0; i < count; ++i) {
            require(memcmp(bench.input, bench.restored, n) == 0, "timed output differs");
            verify_decode(&bench, &points[i]);
        }
    }
    printf("{\"input_bytes\":%zu,\"points\":[", n);
    for (int i = 0; i < count; ++i) {
        if (i) printf(",");
        print_point(&points[i], verify);
    }
    puts("]}");
    for (int i = 0; i < count; ++i) {
        if (points[i].encoder) bench.v2.free_ctx(points[i].encoder);
        if (points[i].decoder) bench.v2.free_ctx(points[i].decoder);
        free(points[i].chunk);
    }
    free(bench.input);
    free(bench.restored);
    v2.destroy();
    bench.v1.destroy();
    dlclose(v2.handle);
    dlclose(bench.v1.handle);
    return 0;
}
