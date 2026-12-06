#define _POSIX_C_SOURCE 200809L
#include "resident_context.h"

#include <dlfcn.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Ubuntu/glibc harness instrumentation. Bookkeeping allocations bypass the counter. */
extern void *__libc_malloc(size_t);
extern void *__libc_calloc(size_t, size_t);
extern void *__libc_realloc(void *, size_t);
extern void __libc_free(void *);

typedef struct Allocation {
    void *pointer;
    size_t bytes;
    struct Allocation *next;
} Allocation;

static Allocation *tracked;
static size_t live_bytes, peak_bytes;
static int recording;

static void die(const char *message) {
    fprintf(stderr, "%s\n", message);
    exit(EXIT_FAILURE);
}

static void remember(void *pointer, size_t bytes) {
    if (!pointer || !recording) return;
    Allocation *node = __libc_malloc(sizeof(*node));
    if (!node) die("allocation ledger exhausted");
    *node = (Allocation){pointer, bytes, tracked};
    tracked = node;
    live_bytes += bytes;
    if (live_bytes > peak_bytes) peak_bytes = live_bytes;
}

static Allocation **find_allocation(void *pointer) {
    Allocation **slot = &tracked;
    while (*slot && (*slot)->pointer != pointer) slot = &(*slot)->next;
    return slot;
}

static void forget(Allocation **slot) {
    Allocation *node = *slot;
    if (!node) return;
    *slot = node->next;
    live_bytes -= node->bytes;
    __libc_free(node);
}

void *malloc(size_t bytes) {
    void *pointer = __libc_malloc(bytes);
    remember(pointer, bytes);
    return pointer;
}

void *calloc(size_t count, size_t bytes) {
    void *pointer = __libc_calloc(count, bytes);
    if (pointer) remember(pointer, count * bytes);
    return pointer;
}

void free(void *pointer) {
    if (pointer) forget(find_allocation(pointer));
    __libc_free(pointer);
}

void *realloc(void *old, size_t bytes) {
    Allocation **slot = old ? find_allocation(old) : NULL;
    void *pointer = __libc_realloc(old, bytes);
    if (old && (pointer || !bytes)) forget(slot);
    remember(pointer, bytes);
    return pointer;
}

static unsigned char *read_all(const char *path, size_t *size) {
    FILE *stream = fopen(path, "rb");
    if (!stream || fseek(stream, 0, SEEK_END)) die("could not open input");
    long length = ftell(stream);
    if (length <= 0 || fseek(stream, 0, SEEK_SET)) die("invalid input length");
    *size = (size_t)length;
    unsigned char *buffer = malloc(*size);
    if (!buffer || fread(buffer, 1, *size, stream) != *size || fclose(stream))
        die("could not read input");
    return buffer;
}

static void *symbol(void *library, const char *name) {
    void *address = dlsym(library, name);
    if (!address) die(name);
    return address;
}

static void verify_counter(void) {
    recording = 1;
    void *first = malloc(1000);
    void *second = calloc(20, 10);
    free(first);
    free(second);
    recording = 0;
    if (live_bytes != 0 || peak_bytes != 1200) die("allocation counter control failed");
}

typedef int64_t (*ReadRegion)(void *, uint64_t, void *, size_t);

static size_t read_peak(ReadRegion read, void *ctx, uint64_t offset,
                        const unsigned char *original, unsigned char *out, size_t length) {
    peak_bytes = live_bytes;
    recording = 1;
    int64_t result = read(ctx, offset, out, length);
    recording = 0;
    if (result != (int64_t)length || memcmp(out, original + offset, length))
        die("read differed from the original");
    return peak_bytes;
}

int main(int argc, char **argv) {
    if (argc != 4) die("usage: region-memory LIB ARCHIVE ORIGINAL");
    verify_counter();
    const size_t length = 16384;
    size_t archive_size, original_size;
    unsigned char *archive = read_all(argv[2], &archive_size);
    unsigned char *original = read_all(argv[3], &original_size);
    unsigned char *out = malloc(length);
    if (!out || original_size < length) die("region exceeds input");
    memset(out, 0, length);
    void *library = dlopen(argv[1], RTLD_NOW | RTLD_LOCAL);
    if (!library) die(dlerror());
    unsigned (*abi)(void) = symbol(library, "hc_abi");
    void *(*open_context)(const void *, size_t, const char *, uint64_t) =
        symbol(library, "hc_open");
    uint64_t (*size_context)(void *) = symbol(library, "hc_size");
    ReadRegion read_region = symbol(library, "hc_region");
    void (*close_context)(void *) = symbol(library, "hc_close");
    if (abi() != 2) die("unexpected reader ABI");

    peak_bytes = 0;
    recording = 1;
    void *ctx = open_context(archive, archive_size, NULL, original_size);
    recording = 0;
    if (!ctx || size_context(ctx) != original_size) die("could not open archive");
    printf("{\"open_live\":%zu,\"open_peak\":%zu,", live_bytes, peak_bytes);

    size_t first_peak = read_peak(read_region, ctx, (original_size - length) / 2,
                                  original, out, length);
    printf("\"first_read_peak\":%zu,\"reads\":[", first_peak);
    uint64_t seed = 20260909;
    for (int q = -12; q < 200; ++q) {
        uint64_t offset;
        if (q == -12) offset = 0;
        else if (q == -11) offset = original_size - length;
        else {
            seed = seed * UINT64_C(6364136223846793005) + UINT64_C(1442695040888963407);
            offset = seed % (original_size - length + 1);
        }
        size_t before = live_bytes;
        size_t peak = read_peak(read_region, ctx, offset, original, out, length);
        if (q >= 0) {
            printf("%s{\"offset\":%" PRIu64 ",\"before\":%zu,\"peak\":%zu,\"after\":%zu}",
                   q ? "," : "", offset, before, peak, live_bytes);
        }
    }
    close_context(ctx);
    printf("],\"live_after_close\":%zu}\n", live_bytes);
    if (live_bytes != 0) die("reader allocations live after closing context");
    dlclose(library);
    free(archive);
    free(original);
    free(out);
    return EXIT_SUCCESS;
}
