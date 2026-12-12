#include "aceapex.h"

#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>

int main() {
    std::vector<unsigned char> source(65536);
    for (std::size_t i = 0; i < source.size(); ++i) {
        source[i] = static_cast<unsigned char>((i / 127) % 7 + i % 19);
    }
    std::vector<unsigned char> archive(aceapex_compress_bound(source.size()));
    const std::int64_t size = aceapex_compress(source.data(), source.size(),
                                              archive.data(), archive.size(), 9, 1);
    if (size < 12 || std::memcmp(archive.data(), "ACEPX2\0\0", 8) != 0) {
        std::fputs("level 9 did not emit a valid ACEPX2 header\n", stderr);
        return 1;
    }
    const unsigned version = archive[8] | (unsigned{archive[9]} << 8) |
        (unsigned{archive[10]} << 16) | (unsigned{archive[11]} << 24);
    if (version != 3) {
        std::fprintf(stderr, "level 9 emitted profile %u, expected fast v3\n", version);
        return 1;
    }
    std::printf("level 9 header profile %u\n", version);
}
