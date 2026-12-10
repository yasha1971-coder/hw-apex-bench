#include "dense.h"

#include <fstream>
#include <iostream>

// Replay the baseline's group predicate. The archive must first pass the actual decoder.
int main(int argc, char** argv) {
    if (argc != 2) return 2;
    std::ifstream in(argv[1], std::ios::binary | std::ios::ate);
    if (!in) return 2;
    const auto size = in.tellg();
    if (size < dense1::header) return 2;
    dense1::Bytes archive(static_cast<size_t>(size));
    in.seekg(0);
    if (!in.read(reinterpret_cast<char*>(archive.data()), archive.size())) return 2;
    using dense1::read;
    const auto* data = archive.data();
    dense1::Bytes output(read<uint64_t>(data + 8));
    if (!dense1::decode(data, archive.size(), output.data(), output.size())) return 1;
    const unsigned frames = read<uint32_t>(data + 20);
    std::array<dense1::Entry, 256> table{};
    for (unsigned i = 0; i < 255; ++i) table[i] = dense1::entry(read<uint16_t>(data + 24 + 2 * i));
    size_t pos = dense1::header;
    uint64_t fast = 0, checked = 0, escapes = 0, table_fast_shape = 0;
    uint64_t literal_only = 0, long_match = 0, repeat = 0;
    for (unsigned f = 0; f < frames; ++f) {
        const unsigned size = read<uint32_t>(data + pos);
        const unsigned commands = read<uint32_t>(data + pos + 4);
        const unsigned offsets = read<uint32_t>(data + pos + 8);
        const unsigned literals = read<uint32_t>(data + pos + 12);
        pos += dense1::frame_header;
        size_t c = 0, o = 0, l = 0, written = 0;
        unsigned group = 0;
        while (c < commands) {
            if (!group && commands - c >= 4 && offsets - o >= 12 &&
                    literals - l >= 60 && size - written >= 192) group = 4;
            const unsigned code = data[pos + c++];
            const auto e = code == 255 ? dense1::entry(read<uint16_t>(data + pos + c)) : table[code];
            if (code == 255) {
                ++escapes;
                c += 2;
            }
            if (!e.length) ++literal_only;
            if (e.length > 32) ++long_match;
            if (e.length && !e.bytes) ++repeat;
            if (e.direct) ++table_fast_shape;
            if (group && e.direct && code != 255) {
                --group;
                ++fast;
            } else {
                group = 0;
                ++checked;
            }
            o += e.bytes;
            l += e.literals;
            written += e.literals + e.length;
        }
        if (c != commands || o != offsets || l != literals || written != size) return 1;
        pos += commands + offsets + literals + dense1::offset_pad + dense1::literal_pad;
    }
    std::cout << "{\"direct\":" << fast << ",\"checked\":" << checked << ",\"escapes\":" << escapes
              << ",\"direct_shape_including_escapes\":" << table_fast_shape << ",\"literal_only\":" << literal_only
              << ",\"long_match\":" << long_match << ",\"repeat\":" << repeat << "}\n";
}
