#include "heavy.h"

#include <fstream>
#include <iostream>
#include <stdexcept>
#include <vector>

namespace {

using Bytes = std::vector<uint8_t>;

Bytes read_file(const char* name) {
    std::ifstream input(name, std::ios::binary | std::ios::ate);
    if (!input || input.tellg() < 0) throw std::runtime_error(name);
    Bytes bytes(static_cast<size_t>(input.tellg()));
    input.seekg(0);
    if (!input.read(reinterpret_cast<char*>(bytes.data()), bytes.size())) throw std::runtime_error(name);
    return bytes;
}

} // namespace

int main(int argc, char** argv) {
    if (argc != 3) return 2;
    try {
        const auto original = read_file(argv[1]), archive = read_file(argv[2]);
        Bytes guarded(original.size() + 128, 0x67);
        auto* const out = guarded.data() + 64;
        if (!heavy_probe::decode(archive.data(), archive.size(), out, original.size()) ||
            !std::equal(original.begin(), original.end(), out) ||
            !std::all_of(guarded.begin(), guarded.begin() + 64, [](auto v) { return v == 0x67; }) ||
            !std::all_of(guarded.end() - 64, guarded.end(), [](auto v) { return v == 0x67; })) return 1;
        std::cout << original.size() << '\t' << archive.size() << "\tbyte-equal\tcanaries-intact\n";
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
