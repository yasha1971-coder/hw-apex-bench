#include "gpu_common.cuh"
#include "dietgpu/ans/GpuANSCodec.h"
#include "dietgpu/utils/StackDeviceMemory.h"

#include <numeric>

int main(int argc, char** argv) {
    if (argc != 2) {
        std::cerr << "usage: diet_gpu ORIGINAL\n";
        return 2;
    }
    try {
        constexpr uint32_t chunk = 64 * 1024;
        constexpr size_t stack_bytes = size_t{4} * 1024 * 1024 * 1024;
        const auto raw = read(argv[1]);
        size_t n = (raw.size() + chunk - 1) / chunk;
        const auto max_chunk = dietgpu::getMaxCompressedSize(chunk);
        const auto stride = (max_chunk + 15) / 16 * 16;
        DeviceBuffer source(raw.size()), archive(stride * n), output(raw.size());
        cuda_check(cudaMemcpy(source.get(), raw.data(), raw.size(), cudaMemcpyHostToDevice));
        std::vector<const void*> in(n), compressed(n);
        std::vector<void*> saved(n), restored(n);
        std::vector<uint32_t> sizes(n);
        for (size_t i = 0; i < n; ++i) {
            size_t offset = i * chunk;
            sizes[i] = std::min<size_t>(chunk, raw.size() - offset);
            in[i] = static_cast<char*>(source.get()) + offset;
            saved[i] = static_cast<char*>(archive.get()) + i * stride;
            compressed[i] = saved[i];
            restored[i] = static_cast<char*>(output.get()) + offset;
        }
        cudaStream_t stream;
        cuda_check(cudaStreamCreate(&stream));
        auto stack = dietgpu::makeStackMemory(stack_bytes);
        auto saved_sizes = stack.alloc<uint32_t>(stream, n);
        auto success = stack.alloc<uint8_t>(stream, n);
        auto decoded_sizes = stack.alloc<uint32_t>(stream, n);
        auto config = dietgpu::ANSCodecConfig();
        dietgpu::ansEncodeBatchPointer(stack, config, n, in.data(), sizes.data(), nullptr,
                                       saved.data(), saved_sizes.data(), stream);
        auto packed_sizes = saved_sizes.copyToHost(stream);
        auto decode = [&] {
            auto status = dietgpu::ansDecodeBatchPointer(stack, config, n, compressed.data(), restored.data(),
                sizes.data(), success.data(), decoded_sizes.data(), stream);
            if (status.error != dietgpu::ANSDecodeError::None)
                throw std::runtime_error("DietGPU decode reported an error");
        };
        auto samples = measure(stream, decode);
        const auto actual = decoded_sizes.copyToHost(stream);
        const auto status = success.copyToHost(stream);
        if (actual != sizes || std::any_of(status.begin(), status.end(), [](auto ok) { return !ok; }))
            throw std::runtime_error("DietGPU per-chunk verification failed");
        exact(output, raw.data(), raw.size());
        size_t stored = 16 + (n + 1) * sizeof(uint64_t);
        for (auto size : packed_sizes) {
            if (!size || size > stride) throw std::runtime_error("DietGPU packed size invalid");
            stored += (size + 15) / 16 * 16;
        }
        std::cout << std::setprecision(10);
        row("dietgpu-ans-vram", raw.size(), stored, stack_bytes, 0, samples);
        cuda_check(cudaStreamSynchronize(stream));
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}
