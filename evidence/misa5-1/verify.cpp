#include "aceapex.h"

#include <cstdint>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <vector>

static std::vector<uint8_t> load(const char* path) {
    std::ifstream input(path, std::ios::binary | std::ios::ate);
    if (!input) throw std::runtime_error("open input");
    std::vector<uint8_t> data(static_cast<size_t>(input.tellg()));
    input.seekg(0);
    if (!input.read(reinterpret_cast<char*>(data.data()), data.size())) throw std::runtime_error("read input");
    return data;
}

int main(int argc, char** argv) {
    try {
        if (argc != 3) return 2;
        const auto input = load(argv[1]), archive = load(argv[2]);
        std::vector<uint8_t> output(input.size());
        const int64_t bytes = aceapex_decompress_ex(archive.data(), archive.size(), output.data(), output.size(),
                                                     1, ACEAPEX_VERIFY_XXH3);
        if (bytes != static_cast<int64_t>(input.size()) || output != input) {
            throw std::runtime_error("stock decoder round trip");
        }
        std::cout << input.size() << '\t' << archive.size() << "\tbyte-equal and XXH3 verified\n";
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
