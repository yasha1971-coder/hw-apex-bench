#define _GNU_SOURCE
#include <errno.h>
#include <inttypes.h>
#include <limits.h>
#include <pthread.h>
#include <sched.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include "blosc2.h"

enum { MAX_READERS = 8, LATENCY_COUNT = 1000, OVERHEAD = 64 };
static const uint64_t warm_min_ns = UINT64_C(250000000);
static const uint64_t batch_min_ns = UINT64_C(1000000000);

typedef struct {
    uint8_t *data;
    int32_t size;
} Buffer;

typedef struct {
    Buffer input, archive;
    int typesize, clevel, block, compcode;
    const char *codec;
} Chunk;

typedef struct {
    const Chunk *chunk;
    int nthreads, sample_limit;
    cpu_set_t affinity;
    pthread_barrier_t *barrier;
    uint64_t warm_ns, warm_count;
    uint64_t start_ns, end_ns, count, thread_cpu_ns;
    uint64_t latencies[LATENCY_COUNT];
    int sample_count;
} Reader;

static void require(int ok, const char *message) {
    if (!ok) {
        fprintf(stderr, "%s\n", message);
        exit(EXIT_FAILURE);
    }
}

static int parse_int(const char *text, int min, int max) {
    char *end = NULL;
    errno = 0;
    long value = strtol(text, &end, 10);
    require(errno == 0 && end != text && *end == '\0' && value >= min && value <= max,
            "invalid integer argument");
    return (int)value;
}

static void require_json_label(const char *text) {
    require(*text != '\0' && strspn(text, "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-:") ==
            strlen(text), "repeat and arm labels must be simple ASCII identifiers");
}

static uint64_t clock_ns(clockid_t clock) {
    struct timespec t;
    require(clock_gettime(clock, &t) == 0, "clock_gettime failed");
    return (uint64_t)t.tv_sec * UINT64_C(1000000000) + (uint64_t)t.tv_nsec;
}

static uint64_t now(void) {
    return clock_ns(CLOCK_MONOTONIC);
}

static uint8_t *allocate(size_t size) {
    void *p = NULL;
    require(size > 0 && posix_memalign(&p, 64, size) == 0, "allocate aligned buffer");
    memset(p, 0, size);
    return p;
}

static Buffer read_file(const char *path, int32_t max_size) {
    FILE *f = fopen(path, "rb");
    require(f != NULL && fseek(f, 0, SEEK_END) == 0, "open input/archive");
    long n = ftell(f);
    require(n > 0 && n <= max_size && fseek(f, 0, SEEK_SET) == 0, "invalid file size");
    Buffer b = {allocate((size_t)n), (int32_t)n};
    require(fread(b.data, 1, (size_t)n, f) == (size_t)n && fclose(f) == 0, "read file");
    return b;
}

static void write_archive(const char *path, const Buffer *archive) {
    FILE *f = fopen(path, "wbx");
    require(f != NULL, "archive output already exists or cannot be opened");
    require(fwrite(archive->data, 1, (size_t)archive->size, f) == (size_t)archive->size &&
            fclose(f) == 0, "write archive");
}

static uint32_t le32(const uint8_t *p) {
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

static int32_t chunk_block(const Chunk *chunk) {
    require(chunk->archive.size >= 16, "archive is shorter than its header");
    const uint8_t *p = chunk->archive.data;
    require(le32(p + 4) == (uint32_t)chunk->input.size &&
            le32(p + 12) == (uint32_t)chunk->archive.size, "archive header size mismatch");
    uint32_t block = le32(p + 8);
    require(block > 0 && block <= (uint32_t)chunk->input.size, "invalid effective block size");
    return (int32_t)block;
}

static Chunk parse_chunk(char **argv) {
    Chunk chunk = {0};
    chunk.typesize = parse_int(argv[3], 1, 8);
    require(chunk.typesize == 1 || chunk.typesize == 2 || chunk.typesize == 4 || chunk.typesize == 8,
            "unsupported typesize");
    chunk.codec = argv[4];
    if (strcmp(chunk.codec, "blizz1") == 0 || strcmp(chunk.codec, "blizz2") == 0) {
        chunk.compcode = BLOSC_BLIZZ;
        chunk.clevel = chunk.codec[5] - '0';
    } else if (strcmp(chunk.codec, "blosclz5") == 0) {
        chunk.compcode = BLOSC_BLOSCLZ;
        chunk.clevel = 5;
    } else if (strcmp(chunk.codec, "lz45") == 0) {
        chunk.compcode = BLOSC_LZ4;
        chunk.clevel = 5;
    } else require(0, "unknown codec");
    chunk.block = parse_int(argv[5], 1024, 16 * 1024 * 1024);
    require(chunk.block % chunk.typesize == 0, "block is misaligned to typesize");
    chunk.input = read_file(argv[2], 16 * 1024 * 1024);
    require(chunk.input.size % chunk.typesize == 0, "input is misaligned to typesize");
    return chunk;
}

static blosc2_context *decoder(int nthreads) {
    blosc2_dparams p = BLOSC2_DPARAMS_DEFAULTS;
    p.nthreads = nthreads;
    blosc2_context *ctx = blosc2_create_dctx(p);
    require(ctx != NULL, "create decoder");
    return ctx;
}

static int32_t decode(blosc2_context *ctx, const Chunk *chunk, const uint8_t *archive, uint8_t *output) {
    return blosc2_decompress_ctx(ctx, archive, chunk->archive.size, output, chunk->input.size);
}

static void verify(blosc2_context *ctx, const Chunk *chunk, const uint8_t *archive, uint8_t *output) {
    require(memcmp(chunk->archive.data, archive, (size_t)chunk->archive.size) == 0, "archive changed");
    memset(output, 0xa5, (size_t)chunk->input.size);
    require(decode(ctx, chunk, archive, output) == chunk->input.size &&
            memcmp(output, chunk->input.data, (size_t)chunk->input.size) == 0, "round trip differs");
}

static void print_chunk(const Chunk *chunk) {
    printf("{\"input_bytes\":%d,\"stored_bytes\":%d,\"requested_block\":%d,\"actual_block\":%d"
           ",\"codec\":\"%s\",\"clevel\":%d,\"typesize\":%d,\"ratio\":%.12g",
           chunk->input.size, chunk->archive.size, chunk->block, chunk_block(chunk),
           chunk->codec, chunk->clevel, chunk->typesize, (double)chunk->input.size / chunk->archive.size);
}

static void make_archive(Chunk *chunk, const char *path) {
    blosc2_cparams p = BLOSC2_CPARAMS_DEFAULTS;
    p.compcode = chunk->compcode;
    p.clevel = chunk->clevel;
    p.typesize = chunk->typesize;
    p.nthreads = 1;
    p.blocksize = chunk->block;
    memset(p.filters, 0, sizeof(p.filters));
    memset(p.filters_meta, 0, sizeof(p.filters_meta));
    if (p.compcode != BLOSC_BLIZZ && chunk->typesize != 1)
        p.filters[BLOSC2_MAX_FILTERS - 1] = BLOSC_SHUFFLE;
    blosc2_context *enc = blosc2_create_cctx(p);
    require(enc != NULL, "create encoder");
    const int32_t capacity = chunk->input.size + OVERHEAD;
    chunk->archive.data = allocate((size_t)capacity);
    chunk->archive.size = blosc2_compress_ctx(enc, chunk->input.data, chunk->input.size,
                                             chunk->archive.data, capacity);
    require(chunk->archive.size >= 16 && chunk->archive.size <= capacity, "invalid compressed length");
    uint8_t *again = allocate((size_t)capacity);
    require(blosc2_compress_ctx(enc, chunk->input.data, chunk->input.size, again, capacity) ==
            chunk->archive.size && memcmp(again, chunk->archive.data, (size_t)chunk->archive.size) == 0,
            "nondeterministic compression");
    blosc2_free_ctx(enc);
    free(again);

    uint8_t *restored = allocate((size_t)chunk->input.size);
    blosc2_context *dec = decoder(1);
    verify(dec, chunk, chunk->archive.data, restored);
    blosc2_free_ctx(dec);

    /*
     * Structural negative only: present one byte less than the compressed
     * chunk declares. No assertion about detection of arbitrary corruption.
     * Use a fresh context so an error cannot affect the valid round trip.
     */
    dec = decoder(1);
    int result = blosc2_decompress_ctx(dec, chunk->archive.data, chunk->archive.size - 1,
                                       restored, chunk->input.size);
    blosc2_free_ctx(dec);
    free(restored);
    require(chunk_block(chunk) > 0, "invalid archive header");
    write_archive(path, &chunk->archive);
    print_chunk(chunk);
    printf(",\"byte_equal\":true,\"deterministic\":true,\"truncation_return\":%d"
           ",\"truncation_rejected\":%s}\n", result, result < 0 ? "true" : "false");
}

static int parse_cpus(const char *list, int *cpus) {
    cpu_set_t permitted, seen;
    require(sched_getaffinity(0, sizeof(permitted), &permitted) == 0, "get inherited affinity");
    CPU_ZERO(&seen);
    char *copy = strdup(list);
    require(copy != NULL, "allocate cpu list");
    char *cursor = copy;
    int count = 0;
    while (cursor != NULL) {
        char *token = strsep(&cursor, ",");
        require(count < MAX_READERS, "too many CPU IDs");
        int cpu = parse_int(token, 0, CPU_SETSIZE - 1);
        require(CPU_ISSET(cpu, &permitted), "CPU not permitted by inherited affinity");
        require(!CPU_ISSET(cpu, &seen), "CPU ID repeated");
        CPU_SET(cpu, &seen);
        cpus[count++] = cpu;
    }
    free(copy);
    return count;
}

static void sync_readers(pthread_barrier_t *barrier) {
    int rc = pthread_barrier_wait(barrier);
    require(rc == 0 || rc == PTHREAD_BARRIER_SERIAL_THREAD, "reader barrier failed");
}

static void *read_worker(void *arg) {
    Reader *r = arg;
    const Chunk *chunk = r->chunk;
    require(pthread_setaffinity_np(pthread_self(), sizeof(r->affinity), &r->affinity) == 0,
            "set reader affinity");

    /* Each reader owns a compressed input copy, output buffer and decoder. */
    uint8_t *archive = allocate((size_t)chunk->archive.size);
    memcpy(archive, chunk->archive.data, (size_t)chunk->archive.size);
    uint8_t *output = allocate((size_t)chunk->input.size);
    blosc2_context *ctx = decoder(r->nthreads);
    verify(ctx, chunk, archive, output);

    /* Warm all readers concurrently, on the same CPUs and contexts as timing. */
    sync_readers(r->barrier);
    uint64_t warm_start = now(), end;
    do {
        require(decode(ctx, chunk, archive, output) == chunk->input.size, "warm decode length differs");
        ++r->warm_count;
        end = now();
    } while (end - warm_start < warm_min_ns);
    r->warm_ns = end - warm_start;
    require(memcmp(output, chunk->input.data, (size_t)chunk->input.size) == 0, "warm decode differs");
    verify(ctx, chunk, archive, output);

    /* Notify main that warmup/verification is done, then await timed start. */
    sync_readers(r->barrier);
    sync_readers(r->barrier);
    uint64_t cpu_start = clock_ns(CLOCK_THREAD_CPUTIME_ID);
    r->start_ns = now();
    do {
        const int collect = r->sample_count < r->sample_limit;
        const uint64_t call_start = collect ? now() : 0;
        const int32_t restored = decode(ctx, chunk, archive, output);
        r->end_ns = now();
        require(restored == chunk->input.size, "timed decode length differs");
        ++r->count;
        if (collect) r->latencies[r->sample_count++] = r->end_ns - call_start;
    } while (r->end_ns - r->start_ns < batch_min_ns || r->sample_count < r->sample_limit);
    r->thread_cpu_ns = clock_ns(CLOCK_THREAD_CPUTIME_ID) - cpu_start;

    /* Do not touch the output for verification until main records process CPU. */
    sync_readers(r->barrier);
    sync_readers(r->barrier);
    require(memcmp(output, chunk->input.data, (size_t)chunk->input.size) == 0, "timed output differs");
    verify(ctx, chunk, archive, output);
    blosc2_free_ctx(ctx);
    free(archive);
    free(output);
    return NULL;
}

static void print_samples(const Reader *r, int count) {
    printf("[");
    int emitted = 0;
    for (int i = 0; i < count; ++i) {
        for (int j = 0; j < r[i].sample_count; ++j) {
            printf("%s%" PRIu64, emitted++ ? "," : "", r[i].latencies[j]);
        }
    }
    printf("]");
}

static void time_read(Chunk *chunk, const char *mode, const char *cpu_list, const char *repeat, const char *arm) {
    int count = 1, threads = 1;
    if (strcmp(mode, "8") == 0) threads = 8;
    else if (strcmp(mode, "8x1") == 0) count = 8;
    else require(strcmp(mode, "1") == 0, "mode must be 1, 8, or 8x1");
    require_json_label(repeat);
    require_json_label(arm);
    int cpus[MAX_READERS];
    const int cpu_count = parse_cpus(cpu_list, cpus);
    if (count == 8 || threads == 8) require(cpu_count == 8, "eight CPU IDs required");
    else require(cpu_count == 1 || cpu_count == 8, "one or eight CPU IDs required");

    pthread_barrier_t barrier;
    require(pthread_barrier_init(&barrier, NULL, (unsigned)count + 1) == 0, "initialize reader barrier");
    pthread_t workers[MAX_READERS];
    Reader readers[MAX_READERS] = {0};
    for (int i = 0; i < count; ++i) {
        Reader *r = &readers[i];
        r->chunk = chunk;
        r->nthreads = threads;
        r->sample_limit = threads == 8 ? 0 : LATENCY_COUNT / count;
        r->barrier = &barrier;
        CPU_ZERO(&r->affinity);
        if (threads == 8) {
            for (int j = 0; j < cpu_count; ++j) CPU_SET(cpus[j], &r->affinity);
        } else CPU_SET(cpus[i], &r->affinity);
        require(pthread_create(&workers[i], NULL, read_worker, r) == 0, "create reader");
    }
    sync_readers(&barrier);
    sync_readers(&barrier);
    uint64_t process_cpu_start = clock_ns(CLOCK_PROCESS_CPUTIME_ID);
    sync_readers(&barrier);
    sync_readers(&barrier);
    const uint64_t process_cpu_ns = clock_ns(CLOCK_PROCESS_CPUTIME_ID) - process_cpu_start;
    sync_readers(&barrier);
    for (int i = 0; i < count; ++i)
        require(pthread_join(workers[i], NULL) == 0, "join reader");
    require(pthread_barrier_destroy(&barrier) == 0, "destroy reader barrier");

    uint64_t start = UINT64_MAX, end = 0, operations = 0;
    for (int i = 0; i < count; ++i) {
        const Reader *r = &readers[i];
        if (r->start_ns < start) start = r->start_ns;
        if (r->end_ns > end) end = r->end_ns;
        operations += r->count;
    }
    const uint64_t elapsed = end - start;
    print_chunk(chunk);
    printf(",\"mode\":\"%s\",\"repeat\":\"%s\",\"arm\":\"%s\",\"readers\":%d,\"nthreads\":%d"
           ",\"cpu_list\":\"%s\",\"byte_equal\":true,\"start_ns\":%" PRIu64
           ",\"end_ns\":%" PRIu64 ",\"elapsed_ns\":%" PRIu64 ",\"count\":%" PRIu64
           ",\"process_cpu_ns\":%" PRIu64 ",\"process_cpu_ratio\":%.12g,\"throughput_MB_s\":%.12g"
           ",\"latency_samples_ns\":",
           mode, repeat, arm, count, threads, cpu_list, start, end, elapsed, operations,
           process_cpu_ns, (double)process_cpu_ns / elapsed, (double)chunk->input.size * operations * 1000 / elapsed);
    print_samples(readers, count);
    printf(",\"reader_metrics\":[");
    for (int i = 0; i < count; ++i) {
        const Reader *r = &readers[i];
        printf("%s{\"reader\":%d,\"start_ns\":%" PRIu64 ",\"end_ns\":%" PRIu64
               ",\"elapsed_ns\":%" PRIu64 ",\"count\":%" PRIu64 ",\"warm_ns\":%" PRIu64
               ",\"warm_count\":%" PRIu64 ",\"thread_cpu_ns\":%" PRIu64 ",\"latency_samples_ns\":",
               i ? "," : "", i, r->start_ns, r->end_ns, r->end_ns - r->start_ns, r->count,
               r->warm_ns, r->warm_count, r->thread_cpu_ns);
        print_samples(r, 1);
        printf("}");
    }
    puts("]}");
}

int main(int argc, char **argv) {
    require((argc == 7 && strcmp(argv[1], "make") == 0) ||
            (argc == 11 && strcmp(argv[1], "read") == 0),
            "usage: bench make INPUT TYPESIZE CODEC BLOCK_BYTES ARCHIVE\n"
            "       bench read INPUT TYPESIZE CODEC BLOCK_BYTES MODE CPU_LIST REPEAT ARM ARCHIVE");
    Chunk chunk = parse_chunk(argv);
    blosc2_init();
    require(blosc2_set_nthreads(1) >= 0, "initialize single-thread default");
    if (strcmp(argv[1], "make") == 0) {
        make_archive(&chunk, argv[6]);
    } else {
        chunk.archive = read_file(argv[10], chunk.input.size + OVERHEAD);
        require(chunk_block(&chunk) > 0, "invalid archive");
        time_read(&chunk, argv[6], argv[7], argv[8], argv[9]);
    }
    free(chunk.archive.data);
    free(chunk.input.data);
    blosc2_destroy();
    return 0;
}
