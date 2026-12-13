#include "gpu_common.cuh"

#include <nvcomp/ans.h>
#include <nvcomp/gdeflate.h>
#include <nvcomp/lz4.h>
#include <nvcomp/zstd.h>

static constexpr size_t CHUNK = 64 * 1024;
static constexpr size_t ALIGNMENT = 16;

static void nv_check(nvcompStatus_t code) {
    if (code != nvcompSuccess) throw std::runtime_error("nvCOMP status " + std::to_string(code));
}

template <typename T>
static void upload(const DeviceBuffer& device, const std::vector<T>& source) {
    cuda_check(cudaMemcpy(device.get(), source.data(), source.size() * sizeof(T), cudaMemcpyHostToDevice));
}

template <typename T>
static void download(std::vector<T>& target, const DeviceBuffer& device) {
    cuda_check(cudaMemcpy(target.data(), device.get(), target.size() * sizeof(T), cudaMemcpyDeviceToHost));
}

__global__ void pack_chunks(char* compact, char* slots, size_t stride, const size_t* offsets,
                            const size_t* lengths) {
    size_t slot = blockIdx.x;
    for (size_t i = threadIdx.x; i < lengths[slot]; i += blockDim.x)
        compact[offsets[slot] + i] = slots[stride * slot + i];
}

static size_t align(size_t bytes) {
    return (bytes + ALIGNMENT - 1) / ALIGNMENT * ALIGNMENT;
}

template <typename C, typename D, typename MaxOutput, typename CT, typename DT, typename Enc, typename Dec>
static void run(const char* codec, const std::vector<char>& raw, C copt, D dopt, MaxOutput max_output,
                CT compress_temp, DT decode_temp, Enc encode, Dec decode) {
    auto n = (raw.size() + CHUNK - 1) / CHUNK;
    DeviceBuffer plain(raw.size()), restored(raw.size());
    std::vector<void*> source(n), sink(n), compressed(n);
    std::vector<size_t> original(n), lengths(n), offsets(n), produced(n);
    std::vector<nvcompStatus_t> statuses(n);
    auto ptr_bytes = n * sizeof(void*);
    auto size_bytes = n * sizeof(size_t);
    DeviceBuffer d_source(ptr_bytes), d_sink(ptr_bytes), d_compressed(ptr_bytes), d_original(size_bytes),
                 d_lengths(size_bytes), d_offsets(size_bytes), d_produced(size_bytes),
                 d_statuses(n * sizeof(nvcompStatus_t));
    cuda_check(cudaMemcpy(plain.get(), raw.data(), raw.size(), cudaMemcpyHostToDevice));
    size_t max_compressed = 0;
    nv_check(max_output(CHUNK, copt, &max_compressed));
    auto stride = align(max_compressed);
    DeviceBuffer slots(stride * n);
    for (size_t i = 0; i < n; ++i) {
        auto offset = CHUNK * i;
        original[i] = std::min(CHUNK, raw.size() - offset);
        source[i] = static_cast<char*>(plain.get()) + offset;
        sink[i] = static_cast<char*>(restored.get()) + offset;
        compressed[i] = static_cast<char*>(slots.get()) + stride * i;
    }
    upload(d_source, source);
    upload(d_sink, sink);
    upload(d_compressed, compressed);
    upload(d_original, original);
    cudaStream_t stream;
    cuda_check(cudaStreamCreate(&stream));
    size_t ctemp = 0, dtemp = 0;
    nv_check(compress_temp(n, CHUNK, copt, &ctemp, raw.size(), stream));
    DeviceBuffer c_scratch(ctemp);
    nv_check(encode(static_cast<const void* const*>(d_source.get()), static_cast<size_t*>(d_original.get()),
                    CHUNK, n, c_scratch.get(), ctemp, static_cast<void**>(d_compressed.get()),
                    static_cast<size_t*>(d_lengths.get()), copt,
                    static_cast<nvcompStatus_t*>(d_statuses.get()), stream));
    cuda_check(cudaStreamSynchronize(stream));
    download(statuses, d_statuses);
    download(lengths, d_lengths);
    size_t archive = 16 + 2 * size_bytes;
    for (size_t i = 0; i < n; ++i) {
        nv_check(statuses[i]);
        if (!lengths[i] || lengths[i] > max_compressed) throw std::runtime_error("nvCOMP chunk length invalid");
        offsets[i] = archive;
        archive += align(lengths[i]);
    }
    DeviceBuffer compact(archive);
    cuda_check(cudaMemsetAsync(compact.get(), 0, archive, stream));
    upload(d_offsets, offsets);
    pack_chunks<<<n, 256, 0, stream>>>(static_cast<char*>(compact.get()), static_cast<char*>(slots.get()),
                                       stride, static_cast<size_t*>(d_offsets.get()),
                                       static_cast<size_t*>(d_lengths.get()));
    cuda_check(cudaGetLastError());
    for (size_t i = 0; i < n; ++i) compressed[i] = static_cast<char*>(compact.get()) + offsets[i];
    cuda_check(cudaStreamSynchronize(stream));
    upload(d_compressed, compressed);
    nv_check(decode_temp(n, CHUNK, dopt, &dtemp, raw.size(), stream));
    DeviceBuffer d_scratch(dtemp);
    auto decode_once = [&] {
        nv_check(decode(static_cast<const void* const*>(d_compressed.get()), static_cast<size_t*>(d_lengths.get()),
                        static_cast<size_t*>(d_original.get()), static_cast<size_t*>(d_produced.get()), n,
                        d_scratch.get(), dtemp, static_cast<void**>(d_sink.get()), dopt,
                        static_cast<nvcompStatus_t*>(d_statuses.get()), stream));
    };
    auto samples = measure(stream, decode_once);
    download(statuses, d_statuses);
    download(produced, d_produced);
    for (auto code : statuses) nv_check(code);
    if (produced != original) throw std::runtime_error("nvCOMP decoded sizes differ");
    exact(restored, raw.data(), raw.size());
    row(codec, raw.size(), archive, dtemp, 0, samples);
    cuda_check(cudaStreamDestroy(stream));
}

#define NVCOMP_CASE(Name, label) \
    run(label, raw, nvcompBatched##Name##CompressDefaultOpts, nvcompBatched##Name##DecompressDefaultOpts, \
        nvcompBatched##Name##CompressGetMaxOutputChunkSize, nvcompBatched##Name##CompressGetTempSize, \
        nvcompBatched##Name##DecompressGetTempSize, nvcompBatched##Name##CompressAsync, \
        nvcompBatched##Name##DecompressAsync)

int main(int argc, char** argv) {
    if (argc != 2) {
        std::cerr << "usage: nv_gpu ORIGINAL\n";
        return 2;
    }
    try {
        std::cout << std::setprecision(10);
        auto raw = read(argv[1]);
        NVCOMP_CASE(LZ4, "nvcomp-lz4-vram");
        NVCOMP_CASE(Gdeflate, "nvcomp-gdeflate-vram");
        NVCOMP_CASE(Zstd, "nvcomp-zstd-vram");
        NVCOMP_CASE(ANS, "nvcomp-ans-vram");
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}
