#pragma once

#include <cuda_runtime.h>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <memory>
#include <random>
#include <stdexcept>
#include <vector>

static void cuda_check(cudaError_t code) {
    if (code != cudaSuccess) throw std::runtime_error(cudaGetErrorString(code));
}

class DeviceBuffer {
public:
    explicit DeviceBuffer(size_t bytes) { cuda_check(cudaMalloc(&ptr_, std::max<size_t>(bytes, 1))); }
    ~DeviceBuffer() { cudaFree(ptr_); }
    DeviceBuffer(const DeviceBuffer&) = delete;
    DeviceBuffer& operator=(const DeviceBuffer&) = delete;
    void* get() const { return ptr_; }
    int* status() const { return static_cast<int*>(ptr_); }
private:
    void* ptr_ = nullptr;
};

class PinnedCopy {
public:
    explicit PinnedCopy(const std::vector<char>& data) {
        cuda_check(cudaMallocHost(&ptr_, data.size()));
        std::memcpy(ptr_, data.data(), data.size());
    }
    ~PinnedCopy() { cudaFreeHost(ptr_); }
    PinnedCopy(const PinnedCopy&) = delete;
    PinnedCopy& operator=(const PinnedCopy&) = delete;
    const void* get() const { return ptr_; }
private:
    void* ptr_ = nullptr;
};

static std::vector<char> read(const char* path) {
    std::ifstream stream(path, std::ios::binary | std::ios::ate);
    auto bytes = stream.tellg();
    if (!stream || bytes <= 0) throw std::runtime_error("missing or empty input");
    std::vector<char> result(static_cast<size_t>(bytes));
    stream.seekg(0);
    if (!stream.read(result.data(), bytes)) throw std::runtime_error("input read failed");
    return result;
}

static void exact(const DeviceBuffer& output, const char* reference, size_t bytes) {
    constexpr size_t chunk = 4 * 1024 * 1024;
    std::vector<char> host(std::min(bytes, chunk));
    for (size_t offset = 0; offset < bytes; offset += chunk) {
        size_t length = std::min(bytes - offset, chunk);
        cuda_check(cudaMemcpy(host.data(), static_cast<const char*>(output.get()) + offset,
                              length, cudaMemcpyDeviceToHost));
        if (std::memcmp(host.data(), reference + offset, length))
            throw std::runtime_error("GPU output differs from original byte sequence");
    }
}

static void check_status(const DeviceBuffer& device_status) {
    int status = -1;
    cuda_check(cudaMemcpy(&status, device_status.get(), sizeof(status), cudaMemcpyDeviceToHost));
    if (status) throw std::runtime_error("ACEAPEX device status " + std::to_string(status));
}

template <typename Work>
static std::vector<double> measure(cudaStream_t stream, Work work, int samples = 10) {
    cudaEvent_t start, stop;
    cuda_check(cudaEventCreate(&start));
    cuda_check(cudaEventCreate(&stop));
    // Bring the same CUDA path to a steady state before either A/A group.
    float elapsed = 0;
    do {
        cuda_check(cudaEventRecord(start, stream));
        for (int i = 0; i < 8; ++i) work();
        cuda_check(cudaEventRecord(stop, stream));
        cuda_check(cudaEventSynchronize(stop));
        float ms = 0;
        cuda_check(cudaEventElapsedTime(&ms, start, stop));
        elapsed += ms;
    } while (elapsed < 250);
    std::vector<double> out;
    for (int n = 0; n < samples; ++n) {
        cuda_check(cudaEventRecord(start, stream));
        work();
        cuda_check(cudaEventRecord(stop, stream));
        cuda_check(cudaEventSynchronize(stop));
        float ms = 0;
        cuda_check(cudaEventElapsedTime(&ms, start, stop));
        if (!std::isfinite(ms) || ms <= 0) throw std::runtime_error("invalid CUDA event time");
        out.push_back(ms);
    }
    cuda_check(cudaEventDestroy(start));
    cuda_check(cudaEventDestroy(stop));
    return out;
}

static void row(const char* path, size_t raw, size_t archive, size_t temp, size_t windows,
                const std::vector<double>& millis) {
    std::cout << "{\"path\":\"" << path << "\",\"raw_bytes\":" << raw
              << ",\"stored_bytes\":" << archive << ",\"temp_bytes\":" << temp
              << ",\"windows\":" << windows << ",\"byte_equal\":true,\"samples_ms\":[";
    for (size_t i = 0; i < millis.size(); ++i) std::cout << (i ? "," : "") << millis[i];
    std::cout << "]}\n";
}
