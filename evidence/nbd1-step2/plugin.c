#define _POSIX_C_SOURCE 200809L
#define NBDKIT_API_VERSION 2
#include <nbdkit-plugin.h>
#define THREAD_MODEL NBDKIT_THREAD_MODEL_SERIALIZE_ALL_REQUESTS

#include "archive.h"
#include "reader.h"
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

#ifdef SEEKABLE
#define ZSTD_STATIC_LINKING_ONLY
#include <zstd_seekable.h>
#endif

typedef struct { size_t offset, packed; } Entry;
typedef struct {
    uint8_t block[BLOCK + PAD];
    void *decoder;
} Worker;

/* Immutable after get_ready. Each single-worker connection owns its decode scratch. */
static char *filename, *profile_path;
static const uint8_t *map;
static size_t map_size, raw_size, block_count;
static Entry *entries;
static uint64_t open_ns, table_ns, scratch_ns;
#ifndef SEEKABLE
static void *ace;
static int legacy;
#endif
enum { PROFILE_ROWS = 1000 };
static Phases profile[PROFILE_ROWS];
static size_t profile_count;

static int config(const char *key, const char *value) {
    if (!strcmp(key, "file") && !filename) {
        filename = nbdkit_absolute_path(value);
        return filename ? 0 : -1;
    }
    if (!strcmp(key, "profile") && !profile_path) {
        profile_path = nbdkit_absolute_path(value);
        return profile_path ? 0 : -1;
    }
#ifndef SEEKABLE
    if (!strcmp(key, "legacy") && !strcmp(value, "1")) { legacy = 1; return 0; }
#endif
    nbdkit_error("unexpected configuration key: %s", key);
    return -1;
}

static int map_file(void) {
    if (!filename) return -1;
    int fd = open(filename, O_RDONLY | O_CLOEXEC);
    if (fd < 0) return -1;
    struct stat status;
    if (fstat(fd, &status) || !S_ISREG(status.st_mode) || status.st_size <= 0 ||
        (uint64_t)status.st_size > SIZE_MAX) { close(fd); return -1; }
    map_size = status.st_size;
    void *p = mmap(NULL, map_size, PROT_READ, MAP_PRIVATE, fd, 0);
    close(fd);
    if (p == MAP_FAILED) return -1;
    map = p;
    return 0;
}

#ifdef SEEKABLE
static int prepare_index(void) {
    ZSTD_seekable *index = ZSTD_seekable_create();
    if (!index) return -1;
    int ok = 0;
    size_t status = ZSTD_seekable_initBuff(index, map, map_size);
    if (ZSTD_isError(status)) goto done;
    block_count = ZSTD_seekable_getNumFrames(index);
    if (!block_count || block_count > map_size / 8 || block_count > INT64_MAX / BLOCK) goto done;
    entries = calloc(block_count, sizeof(*entries));
    if (!entries) goto done;
    size_t end = 0;
    for (size_t i = 0; i < block_count; ++i) {
        uint64_t offset = ZSTD_seekable_getFrameCompressedOffset(index, i);
        uint64_t raw_offset = ZSTD_seekable_getFrameDecompressedOffset(index, i);
        size_t packed = ZSTD_seekable_getFrameCompressedSize(index, i);
        size_t raw = ZSTD_seekable_getFrameDecompressedSize(index, i);
        if (offset != end || raw_offset != i * BLOCK || !packed || packed > map_size - end ||
            !raw || raw > BLOCK || (i + 1 < block_count && raw != BLOCK)) goto done;
        ZSTD_frameHeader header;
        if (ZSTD_getFrameHeader(&header, map + end, packed) || header.frameType != ZSTD_frame ||
            !header.checksumFlag || header.frameContentSize != raw) goto done;
        entries[i] = (Entry){end, packed};
        end += packed;
        raw_size += raw;
    }
    ok = 1;
done:
    ZSTD_seekable_free(index);
    return ok ? 0 : -1;
}
#else
static int prepare_index(void) {
    if (map_size < AXN_HEADER_BYTES || memcmp(map, AXN_MAGIC, 8) ||
        axn_load32(map + 16) != BLOCK || axn_load32(map + 20)) return -1;
    uint64_t raw = axn_load64(map + 8);
    if (!raw || raw > INT64_MAX || raw > SIZE_MAX) return -1;
    raw_size = raw;
    block_count = axn_count(raw, BLOCK);
    if (block_count != axn_load64(map + 24) ||
        block_count > (map_size - AXN_HEADER_BYTES) / AXN_ENTRY_BYTES) return -1;
    if (legacy) {
        entries = calloc(block_count, sizeof(*entries));
        if (!entries) return -1;
    } else if (!(ace = ace_index(block_count))) return -1;
    size_t end = AXN_HEADER_BYTES + block_count * AXN_ENTRY_BYTES;
    const uint8_t *entry = map + AXN_HEADER_BYTES;
    for (size_t i = 0; i < block_count; ++i, entry += AXN_ENTRY_BYTES) {
        uint64_t offset = axn_load64(entry);
        uint32_t packed = axn_load32(entry + 8);
        if (offset > map_size || offset < end || offset - end != axn_padding(end) ||
            !packed || packed > map_size - offset || axn_load32(entry + 12)) return -1;
        if (legacy) entries[i] = (Entry){offset, packed};
        end = offset + packed;
        size_t length = i + 1 < block_count ? BLOCK : (raw_size - i * BLOCK);
        if (!legacy && ace_prepare(ace, i, map + offset, packed, length)) {
            nbdkit_error("cannot prepare member %zu", i);
            return -1;
        }
    }
    return end == map_size ? 0 : -1;
}
#endif

static int ready(void) {
    uint64_t start = now_ns();
    if (map_file()) { nbdkit_error("cannot map input archive"); return -1; }
    open_ns = now_ns() - start;
    start = now_ns();
    if (prepare_index()) { nbdkit_error("invalid or unsupported archive table"); return -1; }
    table_ns = now_ns() - start;
    return 0;
}

static void *open_export(int readonly) {
    (void)readonly;
#ifndef SEEKABLE
    if (legacy) return &legacy;
#endif
    uint64_t start = now_ns();
    Worker *worker = calloc(1, sizeof(*worker));
    if (!worker) return NULL;
#ifdef SEEKABLE
    worker->decoder = ZSTD_createDCtx();
#else
    worker->decoder = ace_worker(ace);
#endif
    if (!worker->decoder) { free(worker); return NULL; }
    scratch_ns = now_ns() - start;
    return worker;
}

static void close_export(void *handle) {
#ifndef SEEKABLE
    if (legacy) return;
#endif
    Worker *worker = handle;
#ifdef SEEKABLE
    ZSTD_freeDCtx(worker->decoder);
#else
    ace_worker_free(worker->decoder);
#endif
    free(worker);
}

static int64_t get_size(void *handle) { (void)handle; return raw_size; }
static int can_write(void *handle) { (void)handle; return 0; }

static int read_export(void *handle, void *buffer, uint32_t count, uint64_t offset, uint32_t flags) {
    (void)flags;
    Worker *worker = handle;
    if (offset > raw_size || count > raw_size - offset) { nbdkit_set_error(EINVAL); return -1; }
    Phases *p = profile_path && profile_count < PROFILE_ROWS ? &profile[profile_count++] : NULL;
    uint64_t started = p ? now_ns() : 0;
    if (p) { p->offset = offset; p->count = count; }
    uint8_t *out = buffer;
    while (count) {
        uint64_t start = p ? now_ns() : 0;
        size_t i = offset / BLOCK, within = offset % BLOCK;
        size_t length = BLOCK - within;
        if (length > count) length = count;
#ifdef SEEKABLE
        Entry entry = entries[i];
        size_t raw = i + 1 < block_count ? BLOCK : raw_size - i * BLOCK;
        if (p) { p->lookup += now_ns() - start; start = now_ns(); }
        size_t result = ZSTD_decompressDCtx(worker->decoder, worker->block, raw,
                                           map + entry.offset, entry.packed);
        if (p) p->decode += now_ns() - start;
        if (ZSTD_isError(result) || result != raw) goto failed;
#else
        if (legacy) {
            Entry entry = entries[i];
            if (p) p->lookup += now_ns() - start;
            if (ace_read_legacy(map + entry.offset, entry.packed, out, within, length, p)) goto failed;
        } else {
            if (p) p->lookup += now_ns() - start;
            if (ace_read_block(ace, worker->decoder, i, worker->block, p)) goto failed;
        }
        if (!legacy)
#endif
        {
            start = p ? now_ns() : 0;
            memcpy(out, worker->block + within, length);
            if (p) p->copy += now_ns() - start;
        }
        out += length;
        offset += length;
        count -= length;
    }
    if (p) p->request = now_ns() - started;
    return 0;
failed:
    nbdkit_set_error(EIO);
    nbdkit_error("block decode or checksum verification failed at %" PRIu64, offset / BLOCK);
    return -1;
}

static void unload(void) {
    if (profile_path) {
        FILE *out = fopen(profile_path, "w");
        if (out) {
            fprintf(out, "%" PRIu64 ",%" PRIu64 ",%" PRIu64 "\n", open_ns, table_ns, scratch_ns);
            for (size_t i = 0; i < profile_count; ++i) {
                const Phases *p = &profile[i];
                fprintf(out, "%" PRIu64 ",%u,%" PRIu64 ",%" PRIu64 ",%" PRIu64 ",%" PRIu64 ",%"
                        PRIu64 ",%" PRIu64 ",%u\n", p->offset, p->count, p->request, p->lookup,
                        p->allocate, p->decode, p->verify, p->copy, p->allocations);
            }
            fclose(out);
        }
    }
#ifndef SEEKABLE
    ace_index_free(ace);
#endif
    if (map) munmap((void *)map, map_size);
    free(entries);
    free(profile_path);
    free(filename);
}

static struct nbdkit_plugin plugin = {
#ifdef SEEKABLE
    .name = "zstd-seekable-64k",
#else
    .name = "aceapex-prepared-64k",
#endif
    .config = config,
    .magic_config_key = "file",
    .get_ready = ready,
    .open = open_export,
    .close = close_export,
    .get_size = get_size,
    .can_write = can_write,
    .pread = read_export,
    .unload = unload,
};

NBDKIT_REGISTER_PLUGIN(plugin)
