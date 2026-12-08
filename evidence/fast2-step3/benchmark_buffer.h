#pragma once

#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <stdexcept>
#include <string>
#include <sys/mman.h>

class BenchmarkBuffer {
public:
    explicit BenchmarkBuffer(size_t size) : length(size), mapped((size + page - 1) & ~(page - 1)) {
        void* base = mmap(nullptr, mapped + page, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
        if (base == MAP_FAILED) throw std::runtime_error("benchmark mmap");
        const auto address = reinterpret_cast<uintptr_t>(base);
        const size_t leading = (-address) & (page - 1);
        bytes = static_cast<uint8_t*>(base) + leading;
        if (leading) munmap(base, leading);
        munmap(bytes + mapped, page - leading);
        if (madvise(bytes, mapped, MADV_HUGEPAGE) != 0) {
            munmap(bytes, mapped);
            throw std::runtime_error("benchmark MADV_HUGEPAGE");
        }
    }

    BenchmarkBuffer(const BenchmarkBuffer&) = delete;
    BenchmarkBuffer& operator=(const BenchmarkBuffer&) = delete;
    ~BenchmarkBuffer() { munmap(bytes, mapped); }

    uint8_t* data() const { return bytes; }
    size_t size() const { return length; }

    size_t huge_bytes() const {
        std::ifstream maps("/proc/self/smaps");
        bool found = false;
        for (std::string line; std::getline(maps, line);) {
            unsigned long begin, end;
            if (std::sscanf(line.c_str(), "%lx-%lx", &begin, &end) == 2) {
                const auto address = reinterpret_cast<uintptr_t>(bytes);
                found = begin <= address && address < end;
            } else if (found) {
                size_t kib;
                if (std::sscanf(line.c_str(), "AnonHugePages: %zu kB", &kib) == 1) return kib * 1024;
            }
        }
        return 0;
    }

private:
    static constexpr size_t page = 2u << 20;
    size_t length, mapped;
    uint8_t* bytes;
};
