#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <inttypes.h>
#include <limits.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include <libdeflate.h>
#include <zlib.h>
#ifdef HAVE_OPENSSL
#include <openssl/sha.h>
#elif defined(HAVE_OPENSSL_ABI)
/* libcrypto.so.3 exposes the stable public one-shot SHA256 API. The ace-core
 * runtime has libcrypto but no development headers; only this API is used. */
#define SHA256_DIGEST_LENGTH 32
extern unsigned char *SHA256(const unsigned char *, size_t, unsigned char *);
#endif

#define WARM_NS UINT64_C(250000000)
#define C_MIN_NS UINT64_C(250000000)
#define D_MIN_NS UINT64_C(1000000000)
#define WARM_PREFIX (1024U * 1024U)
#define GUARD_BYTES 64U

enum variant { LD12, ZT11, ZT12, N_VARIANTS };

struct bench {
    unsigned char *input, *packed, *decoded;
    size_t input_size, capacity;
    struct libdeflate_compressor *ldc;
    struct libdeflate_decompressor *ldd;
    z_stream zc[2], zd;
    int zlib_decoder_enabled;
};

struct timing {
    uint64_t ns, iterations;
};

static void require(int ok, const char *reason)
{
    if (!ok) {
        fprintf(stderr, "FAIL: %s\n", reason);
        exit(EXIT_FAILURE);
    }
}

static uint64_t now_ns(void)
{
    struct timespec t;
    require(clock_gettime(CLOCK_MONOTONIC, &t) == 0, "clock_gettime");
    return (uint64_t)t.tv_sec * UINT64_C(1000000000) + (uint64_t)t.tv_nsec;
}

static unsigned char *allocate(size_t size)
{
    unsigned char *p = malloc(size);
    require(p != NULL, "malloc");
    return p;
}

/* Fault in destination pages before timing. */
static void touch(unsigned char *p, size_t size)
{
    volatile unsigned char *pages = p;
    for (size_t i = 0; i < size; i += 4096)
        pages[i] = 0;
    pages[size - 1] = 0;
}

static void read_input(struct bench *b, const char *path)
{
    FILE *f = fopen(path, "rb");
    require(f != NULL, "open input");
    require(fseeko(f, 0, SEEK_END) == 0, "seek input");
    off_t end = ftello(f);
    require(end > 0 && (uint64_t)end < UINT_MAX, "input outside supported nonempty <4GiB range");
    b->input_size = (size_t)end;
    require(fseeko(f, 0, SEEK_SET) == 0, "rewind input");
    b->input = allocate(b->input_size);
    require(fread(b->input, 1, b->input_size, f) == b->input_size, "read input");
    require(fgetc(f) == EOF && !ferror(f), "input length changed");
    require(fclose(f) == 0, "close input");
}

static void initialize(struct bench *b, int zlib_decoder_enabled)
{
    b->ldc = libdeflate_alloc_compressor(12);
    b->ldd = libdeflate_alloc_decompressor();
    require(b->ldc && b->ldd, "allocate libdeflate contexts");
    b->capacity = libdeflate_deflate_compress_bound(b->ldc, b->input_size);
    for (int i = 0; i < 2; ++i) {
        require(deflateInit2(&b->zc[i], 11 + i, Z_DEFLATED, -15, 8,
                             Z_DEFAULT_STRATEGY) == Z_OK, "raw deflateInit2");
        uLong bound = deflateBound(&b->zc[i], (uLong)b->input_size);
        if (bound > b->capacity)
            b->capacity = (size_t)bound;
    }
    require(b->capacity < UINT_MAX, "compressed bound exceeds zlib buffer limit");
    b->zlib_decoder_enabled = zlib_decoder_enabled;
    if (zlib_decoder_enabled)
        require(inflateInit2(&b->zd, -15) == Z_OK, "raw inflateInit2");
    b->packed = allocate(b->capacity);
    b->decoded = allocate(b->input_size + GUARD_BYTES);
    touch(b->packed, b->capacity);
    touch(b->decoded, b->input_size + GUARD_BYTES);
}

static size_t compress_zlib(z_stream *stream, const unsigned char *input, size_t size,
                            unsigned char *output, size_t capacity)
{
    require(deflateReset(stream) == Z_OK, "deflateReset");
    stream->next_in = (Bytef *)input;
    stream->avail_in = (uInt)size;
    stream->next_out = output;
    stream->avail_out = (uInt)capacity;
    require(deflate(stream, Z_FINISH) == Z_STREAM_END && stream->avail_in == 0,
            "complete single-stream deflate");
    return (size_t)stream->total_out;
}

static size_t compress_one(struct bench *b, enum variant variant, size_t input_size)
{
    size_t result;
    if (variant == LD12)
        result = libdeflate_deflate_compress(b->ldc, b->input, input_size,
                                             b->packed, b->capacity);
    else
        result = compress_zlib(&b->zc[variant - 1], b->input, input_size,
                                 b->packed, b->capacity);
    require(result > 0 && result <= b->capacity, "compression result size");
    return result;
}

static void decompress_one(struct bench *b, enum variant variant, size_t packed_size)
{
    if (variant == LD12) {
        size_t used = 0, restored = 0;
        require(libdeflate_deflate_decompress_ex(b->ldd, b->packed, packed_size,
                    b->decoded, b->input_size, &used, &restored) == LIBDEFLATE_SUCCESS,
                "libdeflate decode");
        require(used == packed_size && restored == b->input_size,
                "libdeflate consumed/restored bytes");
    } else {
        require(b->zlib_decoder_enabled, "zlib decoder disabled");
        require(inflateReset(&b->zd) == Z_OK, "inflateReset");
        b->zd.next_in = b->packed;
        b->zd.avail_in = (uInt)packed_size;
        b->zd.next_out = b->decoded;
        b->zd.avail_out = (uInt)b->input_size;
        require(inflate(&b->zd, Z_FINISH) == Z_STREAM_END &&
                b->zd.avail_in == 0 && b->zd.total_out == b->input_size,
                "complete single-stream inflate");
    }
}

static void reset_guard(struct bench *b)
{
    memset(b->decoded + b->input_size, 0xA5, GUARD_BYTES);
}

static void check_guard(const struct bench *b)
{
    for (size_t i = 0; i < GUARD_BYTES; ++i)
        require(b->decoded[b->input_size + i] == 0xA5, "decoder wrote outside logical output capacity");
}

static void verify_restored(const struct bench *b)
{
    require(memcmp(b->input, b->decoded, b->input_size) == 0, "restored bytes differ");
}

static void cross_check(struct bench *b, size_t packed_size)
{
    reset_guard(b);
    decompress_one(b, LD12, packed_size);
    check_guard(b);
    verify_restored(b);
    if (b->zlib_decoder_enabled) {
        reset_guard(b);
        decompress_one(b, ZT11, packed_size);
        check_guard(b);
        verify_restored(b);
    }
}

static int wrapped_control(struct bench *b, enum variant variant, size_t packed_size)
{
    if (variant == LD12)
        return 0;
    z_stream wrapped = {0};
    require(deflateInit2(&wrapped, variant == ZT11 ? 11 : 12, Z_DEFLATED, 15, 8,
                         Z_DEFAULT_STRATEGY) == Z_OK, "wrapped deflateInit2");
    size_t cap = (size_t)deflateBound(&wrapped, (uLong)b->input_size);
    require(cap < UINT_MAX, "wrapped output bound");
    unsigned char *out = allocate(cap);
    size_t n = compress_zlib(&wrapped, b->input, b->input_size, out, cap);
    int equal = n == packed_size + 6 && memcmp(out + 2, b->packed, packed_size) == 0;
    require(deflateEnd(&wrapped) == Z_OK, "wrapped deflateEnd");
    free(out);
    return equal;
}

static void print_archive(const struct bench *b, enum variant variant, size_t packed_size)
{
    printf("\"codec\":\"%s\",\"level\":%d,\"input_bytes\":%zu,\"archive_bytes\":%zu,",
           variant == LD12 ? "libdeflate" : "zlib-turbo", variant == ZT11 ? 11 : 12,
           b->input_size, packed_size);
#if defined(HAVE_OPENSSL) || defined(HAVE_OPENSSL_ABI)
    unsigned char hash[SHA256_DIGEST_LENGTH];
    require(SHA256(b->packed, packed_size, hash) != NULL, "SHA256");
    printf("\"archive_sha256\":\"");
    for (size_t i = 0; i < sizeof(hash); ++i)
        printf("%02x", (unsigned)hash[i]);
    printf("\",");
#else
    printf("\"archive_sha256\":null,");
#endif
    printf("\"archive_crc32\":\"%08" PRIx32 "\",\"cross_libdeflate_ok\":true,\"cross_zlib_ok\":%s",
           libdeflate_crc32(0, b->packed, packed_size), b->zlib_decoder_enabled ? "true" : "null");
}

static struct timing warm_compress(struct bench *b, enum variant variant, size_t prefix)
{
    struct timing result = {0};
    do {
        uint64_t t = now_ns();
        compress_one(b, variant, prefix);
        result.ns += now_ns() - t;
        ++result.iterations;
    } while (result.ns < WARM_NS);
    return result;
}

static struct timing timed_compress(struct bench *b, enum variant variant, size_t *packed_size)
{
    struct timing result = {0};
    unsigned char *reference = NULL;
    size_t expected = 0;
    do {
        uint64_t t = now_ns();
        size_t n = compress_one(b, variant, b->input_size);
        result.ns += now_ns() - t;
        ++result.iterations;
        if (result.iterations == 1) {
            expected = n;
            if (result.ns < C_MIN_NS) {
                reference = allocate(n);
                memcpy(reference, b->packed, n);
            }
        } else {
            require(n == expected && memcmp(reference, b->packed, n) == 0,
                    "repeated compressed bytes changed");
        }
    } while (result.ns < C_MIN_NS);
    free(reference);
    *packed_size = expected;
    return result;
}

static struct timing timed_decompress(struct bench *b, enum variant variant,
                                      size_t packed_size, uint64_t min_ns)
{
    struct timing result = {0};
    do {
        reset_guard(b);
        uint64_t t = now_ns();
        decompress_one(b, variant, packed_size);
        result.ns += now_ns() - t;
        check_guard(b);
        ++result.iterations;
    } while (result.ns < min_ns);
    return result;
}

static void sample(struct bench *b, enum variant variant, int cycle, int position)
{
    size_t prefix = b->input_size < WARM_PREFIX ? b->input_size : WARM_PREFIX;
    size_t packed_size;
    struct timing warm_c = warm_compress(b, variant, prefix);
    struct timing c = timed_compress(b, variant, &packed_size);
    cross_check(b, packed_size);
    struct timing warm_d = timed_decompress(b, variant, packed_size, WARM_NS);
    verify_restored(b);
    struct timing d = timed_decompress(b, variant, packed_size, D_MIN_NS);
    verify_restored(b);
    printf("{\"kind\":\"timed\",\"cycle\":%d,\"position\":%d,\"lane\":\"%c\",",
           cycle, position, position < 4 ? 'A' : 'B');
    print_archive(b, variant, packed_size);
    printf(",\"warm_c_prefix_bytes\":%zu,\"warm_c_ns\":%" PRIu64
           ",\"warm_c_iterations\":%" PRIu64 ",\"c_ns\":%" PRIu64
           ",\"c_iterations\":%" PRIu64 ",\"warm_d_ns\":%" PRIu64
           ",\"warm_d_iterations\":%" PRIu64 ",\"d_ns\":%" PRIu64
           ",\"d_iterations\":%" PRIu64 ",\"decode_byte_equal\":true,\"output_guard_ok\":true}\n",
           prefix, warm_c.ns, warm_c.iterations, c.ns, c.iterations,
           warm_d.ns, warm_d.iterations, d.ns, d.iterations);
    fflush(stdout);
}

static void checks(struct bench *b, int wrapped)
{
    for (int v = 0; v < N_VARIANTS; ++v) {
        size_t n = compress_one(b, (enum variant)v, b->input_size);
        cross_check(b, n);
        int equal = wrapped && v != LD12 ? wrapped_control(b, (enum variant)v, n) : 0;
        printf("{\"kind\":\"check\",");
        print_archive(b, (enum variant)v, n);
        printf(",\"output_guard_ok\":true,\"wrapped_payload_equal\":%s}\n",
               !wrapped || v == LD12 ? "null" : equal ? "true" : "false");
        fflush(stdout);
    }
}

static void destroy(struct bench *b)
{
    for (int i = 0; i < 2; ++i)
        require(deflateEnd(&b->zc[i]) == Z_OK, "deflateEnd");
    if (b->zlib_decoder_enabled)
        require(inflateEnd(&b->zd) == Z_OK, "inflateEnd");
    libdeflate_free_compressor(b->ldc);
    libdeflate_free_decompressor(b->ldd);
    free(b->decoded);
    free(b->packed);
    free(b->input);
}

int main(int argc, char **argv)
{
    if (argc < 3 || argc > 5) {
        fprintf(stderr, "usage: %s --cycle 1..5 INPUT | --check INPUT [--wrapped] [--libdeflate-only]\n", argv[0]);
        return EXIT_FAILURE;
    }
    struct bench b = {0};
    if (strcmp(argv[1], "--check") == 0) {
        int wrapped = 0, only_libdeflate = 0;
        for (int i = 3; i < argc; ++i) {
            if (strcmp(argv[i], "--wrapped") == 0)
                wrapped = 1;
            else if (strcmp(argv[i], "--libdeflate-only") == 0)
                only_libdeflate = 1;
            else
                require(0, "bad --check option");
        }
        read_input(&b, argv[2]);
        initialize(&b, !only_libdeflate);
        checks(&b, wrapped);
    } else {
        require(argc == 4 && strcmp(argv[1], "--cycle") == 0, "bad command");
        char *end;
        errno = 0;
        long cycle = strtol(argv[2], &end, 10);
        require(!errno && end != argv[2] && *end == '\0' && cycle >= 1 && cycle <= 5, "bad cycle number");
        read_input(&b, argv[3]);
        initialize(&b, 1);
        const enum variant odd[6] = {LD12, ZT11, ZT12, ZT12, ZT11, LD12};
        const enum variant even[6] = {ZT12, ZT11, LD12, LD12, ZT11, ZT12};
        const enum variant *order = cycle % 2 ? odd : even;
        for (int i = 0; i < 6; ++i)
            sample(&b, order[i], (int)cycle, i + 1);
    }
    destroy(&b);
    return EXIT_SUCCESS;
}
