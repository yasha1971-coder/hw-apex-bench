#define _POSIX_C_SOURCE 200809L
#define NBDKIT_API_VERSION 2
#include <nbdkit-plugin.h>
#define THREAD_MODEL NBDKIT_THREAD_MODEL_SERIALIZE_ALL_REQUESTS

#include "aceapex.h"
#include "archive.h"

#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

typedef struct {
    const unsigned char *mapping;
    size_t packed_bytes;
    uint64_t raw_bytes;
    uint32_t block_size;
} Export;

static char *filename;

static int config(const char *key, const char *value) {
    if (strcmp(key, "file") || filename) {
        nbdkit_error("supply one archive with file=PATH");
        return -1;
    }
    filename = nbdkit_absolute_path(value);
    return filename ? 0 : -1;
}

static int config_complete(void) {
    if (filename) return 0;
    nbdkit_error("file=PATH is required");
    return -1;
}

static void unload(void) { free(filename); }

static int validate_index(Export *export) {
    const unsigned char *header = export->mapping;
    if (export->packed_bytes < AXN_HEADER_BYTES || memcmp(header, AXN_MAGIC, 8)) return -1;
    uint64_t raw = axn_load64(header + 8);
    uint32_t block = axn_load32(header + 16);
    if (!raw || raw > INT64_MAX || !axn_block_size_ok(block) || axn_load32(header + 20)) return -1;
    uint64_t count = axn_count(raw, block);
    if (count != axn_load64(header + 24) ||
        count > (export->packed_bytes - AXN_HEADER_BYTES) / AXN_ENTRY_BYTES) return -1;

    uint64_t end = AXN_HEADER_BYTES + count * AXN_ENTRY_BYTES;
    const unsigned char *entry = header + AXN_HEADER_BYTES;
    for (uint64_t i = 0; i < count; ++i, entry += AXN_ENTRY_BYTES) {
        uint64_t offset = axn_load64(entry);
        uint32_t length = axn_load32(entry + 8);
        if (offset > export->packed_bytes || offset < end || offset - end != axn_padding(end) ||
            !length || length > export->packed_bytes - offset || axn_load32(entry + 12)) return -1;
        end = offset + length;
    }
    if (end != export->packed_bytes) return -1;
    export->raw_bytes = raw;
    export->block_size = block;
    return 0;
}

static void *open_export(int readonly) {
    (void)readonly;
    int fd = open(filename, O_RDONLY | O_CLOEXEC);
    if (fd < 0) {
        nbdkit_error("open: %m");
        return NULL;
    }
    struct stat status;
    if (fstat(fd, &status) || !S_ISREG(status.st_mode) || status.st_size <= 0 ||
        (uint64_t)status.st_size > SIZE_MAX) {
        nbdkit_error("expected a nonempty regular archive file");
        close(fd);
        return NULL;
    }
    size_t size = (size_t)status.st_size;
    void *mapping = mmap(NULL, size, PROT_READ, MAP_PRIVATE, fd, 0);
    int map_error = errno;
    close(fd);
    if (mapping == MAP_FAILED) {
        errno = map_error;
        nbdkit_error("mmap: %m");
        return NULL;
    }

    Export *export = malloc(sizeof(*export));
    if (!export) {
        nbdkit_error("could not allocate export state");
        munmap(mapping, size);
        return NULL;
    }
    *export = (Export){.mapping = mapping, .packed_bytes = size};
    if (validate_index(export)) {
        nbdkit_error("invalid ACEAPEX NBD archive index");
        munmap(mapping, size);
        free(export);
        return NULL;
    }
    return export;
}

static void close_export(void *handle) {
    Export *export = handle;
    munmap((void *)export->mapping, export->packed_bytes);
    free(export);
}

static int64_t get_size(void *handle) { return ((Export *)handle)->raw_bytes; }

static int can_write(void *handle) {
    (void)handle;
    return 0;
}

static int pread_export(void *handle, void *buffer, uint32_t count, uint64_t offset, uint32_t flags) {
    (void)flags;
    const Export *export = handle;
    if (offset > export->raw_bytes || count > export->raw_bytes - offset) {
        nbdkit_set_error(EINVAL);
        nbdkit_error("read outside the export");
        return -1;
    }

    unsigned char *out = buffer;
    while (count) {
        uint64_t block_id = offset / export->block_size;
        uint32_t within = (uint32_t)(offset % export->block_size);
        uint32_t length = export->block_size - within;
        if (length > count) length = count;
        const unsigned char *entry = export->mapping + AXN_HEADER_BYTES + block_id * AXN_ENTRY_BYTES;
        const unsigned char *archive = export->mapping + axn_load64(entry);
        int64_t done = aceapex_decompress_region(archive, axn_load32(entry + 8), out, length,
                                                within, length);
        if (done != length) {
            nbdkit_set_error(EIO);
            nbdkit_error("aceapex region decode failed at block %" PRIu64, block_id);
            return -1;
        }
        out += length;
        offset += length;
        count -= length;
    }
    return 0;
}

static struct nbdkit_plugin plugin = {
    .name = "aceapex-region",
    .description = "Read-only ACEAPEX region archive",
    .config = config,
    .config_complete = config_complete,
    .magic_config_key = "file",
    .unload = unload,
    .open = open_export,
    .close = close_export,
    .get_size = get_size,
    .can_write = can_write,
    .pread = pread_export,
};

NBDKIT_REGISTER_PLUGIN(plugin)
