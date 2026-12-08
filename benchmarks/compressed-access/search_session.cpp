#define main upstream_psearch_main
#include "psearch.cpp"
#undef main

#include <iostream>

int main(int argc, char** argv) {
    using Clock = std::chrono::steady_clock;
    auto milliseconds = [](Clock::duration duration) {
        return std::chrono::duration<double, std::milli>(duration).count();
    };
    try {
        if (argc != 3) throw std::runtime_error("search-session REFERENCE.fa ARCHIVE.rr3");
        const auto begin = Clock::now();
        const Ref ref = load_ref(argv[1]);
        Archive archive;
        open_v1(slurp(argv[2]), argv[2], ref.sha, ref.n, archive);
        std::cout.precision(10);
        std::cout << milliseconds(Clock::now() - begin) << '\n';
        for (std::string needle; std::getline(std::cin, needle);) {
            if (needle.size() != K) throw std::runtime_error("expected a 23-mer");
            const auto start = Clock::now();
            uint64_t code = 0;
            for (unsigned char c : needle) {
                const int base = b2(c);
                if (base < 0 || base > 3) throw std::runtime_error("invalid search base");
                code = (code << 2) | static_cast<uint64_t>(base);
            }
            Table table;
            table.build({code});
            const auto reference_hits = scan_reference(ref, table, 1);
            Stage stages;
            std::vector<Hit> hits;
            search_parse(archive, ref, table, reference_hits, hits, stages);
            std::sort(hits.begin(), hits.end());
            std::cout << milliseconds(Clock::now() - start);
            for (const auto& hit : hits) {
                if (hit.contig != 0) throw std::runtime_error("expected exactly one target contig");
                std::cout << '\t' << hit.pos << ':' << int(hit.strand);
            }
            std::cout << '\n';
        }
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
