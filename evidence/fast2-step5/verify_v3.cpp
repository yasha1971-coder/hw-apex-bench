#include "aceapex.h"

#include <cstdint>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <vector>

std::vector<uint8_t> read(const char* path) {
    std::vector<uint8_t> data(std::filesystem::file_size(path));
    std::ifstream input(path, std::ios::binary);
    if (!input.read(reinterpret_cast<char*>(data.data()), data.size())) throw std::runtime_error(path);
    return data;
}

int main(int argc, char** argv) try {
    if (argc < 3) throw std::runtime_error("verify_v3 SOURCE ARCHIVE...");
    const auto original = read(argv[1]);
    std::vector<uint8_t> output(original.size());
    for (int i = 2; i < argc; ++i) {
        const auto archive = read(argv[i]);
        for (size_t n = 0; n < original.size(); ++n) output[n] = ~original[n];
        const auto size = aceapex_decompress_ex(archive.data(), archive.size(), output.data(), output.size(),
                                               1, ACEAPEX_VERIFY_XXH3);
        if (size != int64_t(original.size()) || memcmp(original.data(), output.data(), output.size()) != 0)
            throw std::runtime_error(argv[i]);
        std::cout << std::filesystem::path(argv[i]).filename().string() << '\t'
                  << archive.size() << "\txxh3-and-byte-equal\n";
    }
    return 0;
} catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 1;
}
