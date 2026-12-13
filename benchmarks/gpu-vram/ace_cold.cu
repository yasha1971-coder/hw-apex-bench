#include "aceapex_gpu.h"
#include "cold.cuh"
#include <zstd.h>

class PinnedOutput {
public:
    explicit PinnedOutput(size_t bytes) { cuda_check(cudaMallocHost(&ptr_, bytes)); }
    ~PinnedOutput() { cudaFreeHost(ptr_); }
    PinnedOutput(const PinnedOutput&) = delete;
    PinnedOutput& operator=(const PinnedOutput&) = delete;
    void* get() const { return ptr_; }
private:
    void* ptr_ = nullptr;
};

int main(int argc, char** argv) {
    if (argc != 4) {
        std::cerr << "usage: ace_cold ORIGINAL OPEN_ARCHIVE ZSTD_LONG31\n";
        return 2;
    }
    try {
        std::cout << std::setprecision(10);
        const auto raw = read(argv[1]);
        DeviceBuffer output(raw.size());
        ColdInput input(argv[1]);
        ColdInput ace(argv[2]);
        ColdInput zstd(argv[3]);
        cudaStream_t stream;
        cuda_check(cudaStreamCreate(&stream));
        auto judge = [&] { exact(output, raw.data(), raw.size()); };
        auto copy = [&](const void* host) {
            cuda_check(cudaMemcpyAsync(output.get(), host, raw.size(), cudaMemcpyHostToDevice, stream));
            cuda_check(cudaStreamSynchronize(stream));
        };
        cold("raw-disk-h2d", input, raw.size(), [&] { copy(input.data()); }, judge);

        using Plan = std::unique_ptr<aceapex_gpu_plan, decltype(&aceapex_gpu_plan_destroy)>;
        ace.load();
        Plan plan(aceapex_gpu_plan_create(ace.data(), ace.size(), 0), aceapex_gpu_plan_destroy);
        if (!plan || aceapex_gpu_output_bytes(plan.get()) != raw.size())
            throw std::runtime_error("open archive cannot produce input size");
        const auto temp_bytes = aceapex_gpu_temp_bytes(plan.get());
        DeviceBuffer source(ace.size()), temp(temp_bytes), status(sizeof(int));
        plan.reset();
        cold("aceapex-disk-h2d-decode", ace, raw.size(), [&] {
            plan.reset(aceapex_gpu_plan_create(ace.data(), ace.size(), 0));
            if (!plan || aceapex_gpu_temp_bytes(plan.get()) != temp_bytes)
                throw std::runtime_error("open archive plan outside the measured envelope");
            cuda_check(cudaMemcpyAsync(source.get(), ace.data(), ace.size(), cudaMemcpyHostToDevice, stream));
            if (aceapex_gpu_decompress_async(plan.get(), source.get(), output.get(), temp.get(), status.status(), 0, stream))
                throw std::runtime_error("ACEAPEX disk decode failed");
            cuda_check(cudaStreamSynchronize(stream));
        }, [&] { check_status(status); judge(); plan.reset(); });

        std::unique_ptr<ZSTD_DCtx, decltype(&ZSTD_freeDCtx)> ctx(ZSTD_createDCtx(), ZSTD_freeDCtx);
        if (!ctx || ZSTD_isError(ZSTD_DCtx_setParameter(ctx.get(), ZSTD_d_windowLogMax, 31)))
            throw std::runtime_error("zstd long-window decode setup failed");
        PinnedOutput restored(raw.size());
        cold("zstd-long31-cpu-disk-h2d", zstd, raw.size(), [&] {
            const auto n = ZSTD_decompressDCtx(ctx.get(), restored.get(), raw.size(), zstd.data(), zstd.size());
            if (n != raw.size()) throw std::runtime_error("zstd output differs by length or decoder error");
            copy(restored.get());
        }, judge);
        cuda_check(cudaStreamDestroy(stream));
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}
