#include "aceapex_gpu.h"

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

static int compare(const std::vector<char>& archive, const std::vector<char>& original) {
    using Plan = std::unique_ptr<aceapex_gpu_plan, decltype(&aceapex_gpu_plan_destroy)>;
    Plan plan(aceapex_gpu_plan_create(archive.data(), archive.size(), 0), aceapex_gpu_plan_destroy);
    if (!plan || aceapex_gpu_output_bytes(plan.get()) != original.size())
        throw std::runtime_error("ACEAPEX open archive plan rejected or output size differs");
    auto damaged = std::vector<char>(archive.begin(), archive.begin() + std::min<size_t>(archive.size(), 64));
    damaged.front() ^= 1;
    Plan invalid(aceapex_gpu_plan_create(damaged.data(), damaged.size(), 0), aceapex_gpu_plan_destroy);
    if (invalid) throw std::runtime_error("corrupt archive header was accepted");
    std::cerr << "negative header control PASS\n";

    auto tmp_bytes = aceapex_gpu_temp_bytes(plan.get());
    DeviceBuffer source(archive.size()), output(original.size()), temp(tmp_bytes), status(sizeof(int));
    PinnedCopy host_archive(archive), host_raw(original);
    cudaStream_t stream;
    cuda_check(cudaStreamCreate(&stream));
    auto h2d = [&] {
        cuda_check(cudaMemcpyAsync(source.get(), host_archive.get(), archive.size(), cudaMemcpyHostToDevice, stream));
    };
    auto decode = [&](unsigned flags) {
        if (aceapex_gpu_decompress_async(plan.get(), source.get(), output.get(), temp.get(), status.status(),
                                         flags, stream)) throw std::runtime_error("ACEAPEX CUDA launch rejected");
    };
    auto judge = [&] {
        cuda_check(cudaStreamSynchronize(stream));
        check_status(status);
        exact(output, original.data(), original.size());
    };
    h2d();
    decode(ACEAPEX_GPU_VERIFY_XXH3);
    judge();
    auto resident = measure(stream, [&] { decode(0); });
    judge();
    row("aceapex-vram", original.size(), archive.size(), tmp_bytes, 0, resident);
    auto compressed = measure(stream, [&] { h2d(); decode(0); });
    judge();
    row("aceapex-pinned-h2d-decode", original.size(), archive.size(), tmp_bytes, 0, compressed);
    auto raw = measure(stream, [&] {
        cuda_check(cudaMemcpyAsync(output.get(), host_raw.get(), original.size(), cudaMemcpyHostToDevice, stream));
    });
    exact(output, original.data(), original.size());
    row("raw-pinned-h2d", original.size(), original.size(), 0, 0, raw);

    constexpr size_t window = 16 * 1024;
    if (original.size() >= window) {
        constexpr size_t n = 10000;
        std::mt19937_64 rng(20261127);
        std::vector<uint64_t> offsets(n);
        for (auto& offset : offsets) offset = rng() % (original.size() - window + 1);
        auto scratch = aceapex_gpu_windows_temp_bytes(plan.get(), n, window);
        DeviceBuffer device_offsets(n * sizeof(uint64_t)), windows(n * window), work(scratch);
        cuda_check(cudaMemcpy(device_offsets.get(), offsets.data(), n * sizeof(uint64_t), cudaMemcpyHostToDevice));
        auto extract = [&] {
            if (aceapex_gpu_decompress_windows_async(plan.get(), source.get(),
                static_cast<const uint64_t*>(device_offsets.get()), n, window, windows.get(), work.get(),
                status.status(), stream)) throw std::runtime_error("ACEAPEX windows launch rejected");
        };
        auto samples = measure(stream, extract, 100);
        check_status(status);
        std::vector<char> host_windows(n * window);
        cuda_check(cudaMemcpy(host_windows.data(), windows.get(), host_windows.size(), cudaMemcpyDeviceToHost));
        for (size_t i = 0; i < n; ++i)
            if (std::memcmp(host_windows.data() + i * window, original.data() + offsets[i], window))
                throw std::runtime_error("ACEAPEX windows differ from input");
        row("aceapex-window-batch", n * window, archive.size(), scratch, n, samples);
    }
    cuda_check(cudaStreamDestroy(stream));
    return 0;
}

int main(int argc, char** argv) {
    if (argc != 3) {
        std::cerr << "usage: ace_gpu OPEN_ARCHIVE ORIGINAL\n";
        return 2;
    }
    try {
        std::cout << std::setprecision(10);
        return compare(read(argv[1]), read(argv[2]));
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}
