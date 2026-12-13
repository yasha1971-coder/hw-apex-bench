#pragma once

#include "gpu_common.cuh"

#include <cerrno>
#include <chrono>
#include <fcntl.h>
#include <sstream>
#include <sys/stat.h>
#include <unistd.h>

class ColdInput {
public:
    explicit ColdInput(const char* path) {
        fd_ = open(path, O_RDONLY | O_CLOEXEC);
        struct stat st {};
        if (fd_ < 0 || fstat(fd_, &st) || st.st_size <= 0) throw std::runtime_error("invalid disk input");
        size_ = st.st_size;
        if (fsync(fd_)) throw std::runtime_error("could not flush disk input");
        cuda_check(cudaMallocHost(&host_, size_));
    }
    ~ColdInput() { cudaFreeHost(host_); close(fd_); }
    ColdInput(const ColdInput&) = delete;
    ColdInput& operator=(const ColdInput&) = delete;
    size_t size() const { return size_; }
    const char* data() const { return static_cast<const char*>(host_); }
    void evict() {
        if (posix_fadvise(fd_, 0, 0, POSIX_FADV_DONTNEED))
            throw std::runtime_error("could not evict disk input pages");
    }
    void load() {
        for (size_t offset = 0; offset < size_;) {
            const auto len = std::min<size_t>(size_ - offset, 32 * 1024 * 1024);
            auto count = pread(fd_, static_cast<char*>(host_) + offset, len, offset);
            if (count < 0 && errno == EINTR) continue;
            if (count <= 0) throw std::runtime_error("disk input short read");
            offset += count;
        }
    }
private:
    int fd_ = -1;
    void* host_ = nullptr;
    size_t size_ = 0;
};

static uint64_t disk_reads() {
    std::ifstream in("/proc/self/io");
    std::string row;
    while (std::getline(in, row)) {
        if (row.rfind("read_bytes:", 0) == 0) return std::stoull(row.substr(11));
    }
    throw std::runtime_error("kernel disk read accounting unavailable");
}

template <typename Work, typename Judge>
static void cold(const char* name, ColdInput& input, size_t original_bytes, Work work, Judge judge) {
    // Exclude corpus/codec construction; include page-cache misses, H2D and decoding.
    std::vector<uint64_t> read_bytes;
    std::vector<double> times;
    for (int i = 0; i < 7; ++i) {
        input.evict();
        auto before = disk_reads();
        auto start = std::chrono::steady_clock::now();
        input.load();
        work();
        auto stop = std::chrono::steady_clock::now();
        auto reads = disk_reads() - before;
        judge();
        if (i) {
            read_bytes.push_back(reads);
            times.push_back(std::chrono::duration<double, std::milli>(stop - start).count());
        }
    }
    std::cout << "{\"path\":\"" << name << "\",\"raw_bytes\":" << original_bytes
              << ",\"stored_bytes\":" << input.size() << ",\"byte_equal\":true,\"samples_ms\":[";
    for (size_t i = 0; i < times.size(); ++i) std::cout << (i ? "," : "") << times[i];
    std::cout << "],\"read_bytes\":[";
    for (size_t i = 0; i < read_bytes.size(); ++i) std::cout << (i ? "," : "") << read_bytes[i];
    std::cout << "]}\n";
}
