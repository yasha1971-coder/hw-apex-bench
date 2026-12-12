#include <sdsl/suffix_arrays.hpp>

#include <algorithm>
#include <chrono>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

using Index = sdsl::csa_wt<sdsl::wt_huff<sdsl::rrr_vector<63>>, 32, 64>;
using Clock = std::chrono::steady_clock;

static double milliseconds(Clock::time_point start) {
    return std::chrono::duration<double, std::milli>(Clock::now() - start).count();
}

static std::string reverse_complement(std::string word) {
    std::reverse(word.begin(), word.end());
    for (char& c : word) {
        switch (c) {
            case 'A': c = 'T'; break;
            case 'C': c = 'G'; break;
            case 'G': c = 'C'; break;
            case 'T': c = 'A'; break;
            default: throw std::runtime_error("query contains non-ACGT bases");
        }
    }
    return word;
}

static std::string extract(const Index& index, size_t offset, size_t length) {
    const size_t size = index.size() - 1;
    if (offset > size || length > size - offset) throw std::runtime_error("extract out of range");
    return length ? sdsl::extract(index, offset, offset + length - 1) : std::string{};
}

int main(int argc, char** argv) {
    try {
        Index index;
        if (argc == 4 && std::string(argv[1]) == "build") {
            sdsl::construct(index, argv[2], 1);
            if (!sdsl::store_to_file(index, argv[3])) throw std::runtime_error("store FM-index failed");
            return 0;
        }
        if (argc != 3) throw std::runtime_error("usage: fm-index build RAW IDX | session IDX | restore IDX");
        const std::string mode = argv[1];
        const auto load_start = Clock::now();
        if (!sdsl::load_from_file(index, argv[2]) || !index.size()) throw std::runtime_error("load FM-index failed");
        const double load = milliseconds(load_start);
        if (mode == "restore") {
            constexpr size_t block = 1 << 16;
            for (size_t i = 0, size = index.size() - 1; i < size; i += block) {
                const auto output = extract(index, i, std::min(block, size - i));
                std::cout.write(output.data(), output.size());
            }
            return !std::cout;
        }
        if (mode != "session") throw std::runtime_error("unknown FM-index mode");
        std::cout << load << '\n';
        for (char command; std::cin >> command;) {
            if (command == 'Q') {
                std::string word;
                if (!(std::cin >> word) || word.size() != 23) throw std::runtime_error("expected one 23-mer");
                const auto reverse = reverse_complement(word);
                const auto start = Clock::now();
                std::vector<std::pair<size_t, int>> hits;
                for (size_t position : sdsl::locate(index, word.begin(), word.end())) hits.emplace_back(position, 0);
                for (size_t position : sdsl::locate(index, reverse.begin(), reverse.end())) hits.emplace_back(position, 1);
                std::sort(hits.begin(), hits.end());
                std::cout << 'Q' << '\t' << milliseconds(start);
                for (const auto& hit : hits) std::cout << '\t' << hit.first << ':' << hit.second;
                std::cout << '\n';
            } else if (command == 'E') {
                size_t offset, length;
                if (!(std::cin >> offset >> length)) throw std::runtime_error("expected extract offset and length");
                const auto start = Clock::now();
                const auto output = extract(index, offset, length);
                const auto elapsed = milliseconds(start);
                constexpr char hex[] = "0123456789abcdef";
                std::cout << 'E' << '\t' << elapsed << '\t';
                for (unsigned char byte : output) std::cout << hex[byte >> 4] << hex[byte & 15];
                std::cout << '\n';
            } else throw std::runtime_error("unknown FM-index command");
        }
        return !std::cin.eof() || !std::cout;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
