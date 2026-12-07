#define _POSIX_C_SOURCE 200809L
#include "aceapex.h"
#include "archive.h"

#include <fcntl.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

static void die(const char *message) {
    fprintf(stderr, "%s\n", message);
    exit(EXIT_FAILURE);
}

static void write_bytes(FILE *file, const void *data, size_t count) {
    if (fwrite(data, 1, count, file) != count) die("could not write archive");
}

int main(int argc, char **argv) {
    if (argc != 5) die("usage: axn-pack 65536|1048576 INPUT NEW_ARCHIVE LEVEL");
    int level = atoi(argv[4]);
    if (!((level >= 5 && level <= 8) || level == 11 || level == 12)) die("unsupported level");
    uint32_t block_size;
    if (!strcmp(argv[1], "65536")) block_size = 65536;
    else if (!strcmp(argv[1], "1048576")) block_size = 1048576;
    else die("unsupported archive block size");

    FILE *input = fopen(argv[2], "rb");
    struct stat status;
    if (!input || fstat(fileno(input), &status) || !S_ISREG(status.st_mode) || status.st_size <= 0)
        die("input must be a nonempty regular file");
    uint64_t bytes = (uint64_t)status.st_size;
    uint64_t count = axn_count(bytes, block_size);
    if (count > (SIZE_MAX - AXN_HEADER_BYTES) / AXN_ENTRY_BYTES)
        die("archive index is too large");

    size_t index_bytes = (size_t)count * AXN_ENTRY_BYTES;
    size_t capacity = aceapex_compress_bound(block_size);
    unsigned char *index = calloc(1, index_bytes);
    unsigned char *raw = malloc(block_size);
    unsigned char *packed = malloc(capacity);
    if (!index || !raw || !packed || !capacity || capacity > UINT32_MAX)
        die("could not allocate encoder buffers");

    int fd = open(argv[3], O_WRONLY | O_CLOEXEC | O_CREAT | O_EXCL, 0600);
    FILE *output = fd < 0 ? NULL : fdopen(fd, "wb");
    uint64_t offset = AXN_HEADER_BYTES + index_bytes;
    if (!output || fseeko(output, (off_t)offset, SEEK_SET)) die("could not create new archive");
    uint64_t remaining = bytes;
    const unsigned char zeros[8] = {0};
    for (uint64_t i = 0; i < count; ++i) {
        size_t length = remaining < block_size ? (size_t)remaining : block_size;
        if (fread(raw, 1, length, input) != length) die("input changed or could not be read");
        int64_t compressed = aceapex_compress(raw, length, packed, capacity, level, 1);
        if (compressed <= 0 || (uint64_t)compressed > capacity) die("aceapex compression failed");

        size_t padding = axn_padding(offset);
        write_bytes(output, zeros, padding);
        offset += padding;
        unsigned char *entry = index + i * AXN_ENTRY_BYTES;
        axn_store64(entry, offset);
        axn_store32(entry + 8, (uint32_t)compressed);
        write_bytes(output, packed, (size_t)compressed);
        offset += (uint64_t)compressed;
        remaining -= length;
    }

    unsigned char header[AXN_HEADER_BYTES] = {0};
    memcpy(header, AXN_MAGIC, 8);
    axn_store64(header + 8, bytes);
    axn_store32(header + 16, block_size);
    axn_store64(header + 24, count);
    if (fseeko(output, 0, SEEK_SET)) die("could not write archive header");
    write_bytes(output, header, sizeof(header));
    write_bytes(output, index, index_bytes);
    if (fclose(output) || fclose(input)) die("could not close archive or input");
    printf("%" PRIu64 " bytes in %" PRIu64 " blocks -> %" PRIu64 " bytes\n", bytes, count, offset);
    free(packed);
    free(raw);
    free(index);
    return 0;
}
