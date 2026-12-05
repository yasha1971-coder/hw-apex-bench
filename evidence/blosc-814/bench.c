#define _POSIX_C_SOURCE 200809L
#include <dlfcn.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

enum { ROUNDS = 5, OVERHEAD = 64 };

typedef struct {
    void *handle;
    void (*init)(void);
    void (*destroy)(void);
    int (*threads1)(int);
    int16_t (*threads2)(int16_t);
    int (*compressor)(const char *);
    void (*blocksize)(size_t);
    int (*compress)(int, int, size_t, size_t, const void *, void *, size_t);
    int (*decompress)(const void *, void *, size_t);
} Api;

typedef struct {
    Api *api;
    uint8_t *compressed;
    int bytes;
    uint32_t block;
} Lane;

typedef struct { uint64_t ns, calls; } Sample;

static void require(int ok, const char *description) {
    if (!ok) { fprintf(stderr, "%s\n", description); exit(1); }
}

static void *symbol(void *handle, const char *name) {
    void *p = dlsym(handle, name);
    require(p != NULL, name);
    return p;
}

static Api load(const char *file, int newer) {
    Api api = {0};
    api.handle = dlopen(file, RTLD_NOW | RTLD_LOCAL);
    if (!api.handle) { fprintf(stderr, "%s\n", dlerror()); exit(1); }
    api.init = symbol(api.handle, newer ? "blosc2_init" : "blosc_init");
    api.destroy = symbol(api.handle, newer ? "blosc2_destroy" : "blosc_destroy");
    if (newer) api.threads2 = symbol(api.handle, "blosc2_set_nthreads");
    else api.threads1 = symbol(api.handle, "blosc_set_nthreads");
    api.compressor = symbol(api.handle, newer ? "blosc1_set_compressor" : "blosc_set_compressor");
    api.blocksize = symbol(api.handle, newer ? "blosc1_set_blocksize" : "blosc_set_blocksize");
    api.compress = symbol(api.handle, newer ? "blosc1_compress" : "blosc_compress");
    api.decompress = symbol(api.handle, newer ? "blosc1_decompress" : "blosc_decompress");
    api.init();
    if (newer) require(api.threads2(1) >= 0, "c-blosc2 thread setup");
    else require(api.threads1(1) >= 0, "C-Blosc thread setup");
    return api;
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

static Sample batch(Lane *lane, int level, size_t typesize, const void *input, size_t n, uint64_t minimum) {
    const uint64_t start = now();
    uint64_t end, calls = 0;
    do {
        require(lane->api->compress(level, 1, typesize, n, input, lane->compressed, n + OVERHEAD) == lane->bytes,
                "compressed size changed during sampling");
        ++calls;
        end = now();
    } while (end - start < minimum);
    return (Sample){end - start, calls};
}

static void save(const char *prefix, int lane, const Lane *value) {
    char name[4096];
    require(snprintf(name, sizeof(name), "%s.v%d", prefix, lane + 1) < (int)sizeof(name), "chunk path too long");
    FILE *f = fopen(name, "wb");
    require(f && fwrite(value->compressed, 1, (size_t)value->bytes, f) == (size_t)value->bytes && fclose(f) == 0,
            "write control chunk");
}

int main(int argc, char **argv) {
    require(argc == 9 || argc == 10, "usage: bench LIB1 LIB2 INPUT TYPESIZE LEVEL CODEC BLOCK verify|run|aa-v1|aa-v2 [CHUNK_PREFIX]");
    const size_t typesize = (size_t)strtoul(argv[4], NULL, 10);
    const int level = (int)strtol(argv[5], NULL, 10);
    const size_t block = (size_t)strtoul(argv[7], NULL, 10);
    const char *mode = argv[8];
    const int verify = strcmp(mode, "verify") == 0;
    const int aa1 = strcmp(mode, "aa-v1") == 0;
    const int aa2 = strcmp(mode, "aa-v2") == 0;
    require(verify || aa1 || aa2 || strcmp(mode, "run") == 0, "unknown mode");
    require(argc == 9 || verify, "only verify can write chunks");

    FILE *file = fopen(argv[3], "rb");
    require(file && fseek(file, 0, SEEK_END) == 0, "open benchmark input");
    const long length = ftell(file);
    require(length >= 1024 && length <= 16 * 1024 * 1024 && typesize && (size_t)length % typesize == 0, "input length");
    const size_t n = (size_t)length;
    uint8_t *input = buffer(n), *restored = buffer(n);
    rewind(file);
    require(fread(input, 1, n, file) == n && fclose(file) == 0, "read input");

    Api apis[2] = {load(argv[1], 0), load(argv[2], 1)};
    for (int i = 0; i < 2; ++i) {
        require(apis[i].compressor(argv[6]) >= 0, "set stock compressor");
        /* C-Blosc 1.x applies its split-mode typesize factor even to a forced block. */
        size_t requested = i == 0 && strcmp(argv[6], "zstd") != 0 ? block / typesize : block;
        apis[i].blocksize(requested);
    }
    Lane lanes[2] = {{.api = &apis[aa2 ? 1 : 0]}, {.api = &apis[aa1 ? 0 : 1]}};
    for (int i = 0; i < 2; ++i) {
        Lane *lane = &lanes[i];
        lane->compressed = buffer(n + OVERHEAD);
        lane->bytes = lane->api->compress(level, 1, typesize, n, input, lane->compressed, n + OVERHEAD);
        require(lane->bytes >= 16 && (size_t)lane->bytes <= n + OVERHEAD, "compress control");
        lane->block = le32(lane->compressed + 8);
        require(le32(lane->compressed + 4) == n && le32(lane->compressed + 12) == (uint32_t)lane->bytes &&
                lane->block > 0 && lane->block <= n, "chunk header control");
        require(lane->api->decompress(lane->compressed, restored, n) == (int)n &&
                memcmp(input, restored, n) == 0, "round trip differs");
        if (argc == 10) save(argv[9], i, lane);
    }

    Sample samples[ROUNDS][2];
    Sample warm[2] = {{0}};
    if (!verify) {
        for (int i = 0; i < 2; ++i) warm[i] = batch(&lanes[i], level, typesize, input, n, 250000000);
        for (int j = 0; j < ROUNDS; ++j) {
            int first = j % 2;
            samples[j][first] = batch(&lanes[first], level, typesize, input, n, 20000000);
            samples[j][1 - first] = batch(&lanes[1 - first], level, typesize, input, n, 20000000);
        }
        for (int i = 0; i < 2; ++i) {
            Lane *lane = &lanes[i];
            require(lane->api->decompress(lane->compressed, restored, n) == (int)n &&
                    memcmp(input, restored, n) == 0, "last timed chunk differs");
        }
    }

    printf("{\"bytes\":[%d,%d],\"actual_block\":[%" PRIu32 ",%" PRIu32 "],\"warm_ns\":[%" PRIu64 ",%" PRIu64 "],\"rounds\":[",
           lanes[0].bytes, lanes[1].bytes, lanes[0].block, lanes[1].block, warm[0].ns, warm[1].ns);
    for (int j = 0; !verify && j < ROUNDS; ++j) {
        printf("%s[[%" PRIu64 ",%" PRIu64 "],[%" PRIu64 ",%" PRIu64 "]]",
               j ? "," : "", samples[j][0].ns, samples[j][0].calls, samples[j][1].ns, samples[j][1].calls);
    }
    puts("],\"restored_equal\":true}");
    for (int i = 0; i < 2; ++i) { apis[i].destroy(); dlclose(apis[i].handle); free(lanes[i].compressed); }
    free(input);
    free(restored);
    return 0;
}
