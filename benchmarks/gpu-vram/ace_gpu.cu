#include "aceapex_gpu.h"

#include "gpu_common.cuh"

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
