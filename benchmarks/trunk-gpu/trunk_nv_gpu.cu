#include "trunk_gpu_common.cuh"
#include <nvcomp/ans.h>
#include <nvcomp/lz4.h>
#include <nvcomp/zstd.h>

static constexpr size_t CHUNK = 64 * 1024;
static constexpr size_t ALIGNMENT = 16;

static void nv_check(nvcompStatus_t status) {
    if (status != nvcompSuccess) throw std::runtime_error("nvCOMP status " + std::to_string(status));
}

template <typename T>
static void upload(const DeviceBuffer& device, const std::vector<T>& source) {
    cuda_check(cudaMemcpy(device.get(), source.data(), source.size() * sizeof(T), cudaMemcpyHostToDevice));
}

template <typename T>
static void download(std::vector<T>& target, const DeviceBuffer& device) {
    cuda_check(cudaMemcpy(target.data(), device.get(), target.size() * sizeof(T), cudaMemcpyDeviceToHost));
}

__global__ void pack_chunks(char* compact, const char* slots, size_t stride,
                            const size_t* offsets, const size_t* lengths) {
    size_t slot = blockIdx.x;
    for (size_t i = threadIdx.x; i < lengths[slot]; i += blockDim.x)
        compact[offsets[slot] + i] = slots[stride * slot + i];
}

static size_t align(size_t bytes) { return (bytes + ALIGNMENT - 1) / ALIGNMENT * ALIGNMENT; }

template <typename C, typename D, typename MaxOutput, typename CT, typename DT, typename Enc, typename Dec>
static void run(const std::string& codec, const std::vector<char>& raw, C copt, D dopt, MaxOutput max_output,
                CT compress_temp, DT decode_temp, Enc encode, Dec decode) {
    static_assert(sizeof(size_t) == 8, "the packed index uses 64-bit offsets and sizes");
    size_t n = (raw.size() + CHUNK - 1) / CHUNK;
    DeviceBuffer plain(raw.size()), restored(raw.size());
    std::vector<void*> source(n), sink(n), compressed(n);
    std::vector<size_t> original(n), lengths(n), offsets(n), produced(n);
    std::vector<nvcompStatus_t> statuses(n);
    size_t ptr_bytes = n * sizeof(void*), size_bytes = n * sizeof(size_t);
    DeviceBuffer d_source(ptr_bytes), d_sink(ptr_bytes), d_compressed(ptr_bytes), d_original(size_bytes),
                 d_lengths(size_bytes), d_offsets(size_bytes), d_produced(size_bytes),
                 d_statuses(n * sizeof(nvcompStatus_t));
    cuda_check(cudaMemcpy(plain.get(), raw.data(), raw.size(), cudaMemcpyHostToDevice));
    size_t max_compressed = 0;
    nv_check(max_output(CHUNK, copt, &max_compressed));
    size_t stride = align(max_compressed);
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
    // nvCOMP 5.3 exposes the async temp-size API without a stream argument.
    nv_check(compress_temp(n, CHUNK, copt, &ctemp, raw.size()));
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
        if (!lengths[i] || lengths[i] > max_compressed) throw std::runtime_error("invalid compressed length");
        offsets[i] = archive;
        archive += align(lengths[i]);
    }
    DeviceBuffer compact(archive);
    cuda_check(cudaMemsetAsync(compact.get(), 0, archive, stream));
    cuda_check(cudaStreamSynchronize(stream));
    upload(d_offsets, offsets);
    pack_chunks<<<n, 256, 0, stream>>>(static_cast<char*>(compact.get()), static_cast<const char*>(slots.get()),
                                       stride, static_cast<size_t*>(d_offsets.get()),
                                       static_cast<size_t*>(d_lengths.get()));
    cuda_check(cudaGetLastError());
    cuda_check(cudaStreamSynchronize(stream));
    std::vector<char> packed(archive);
    cuda_check(cudaMemcpy(packed.data(), compact.get(), archive, cudaMemcpyDeviceToHost));
    const uint64_t header[] = {raw.size(), n};
    std::memcpy(packed.data(), header, 16);
    std::memcpy(packed.data() + 16, offsets.data(), size_bytes);
    std::memcpy(packed.data() + 16 + size_bytes, lengths.data(), size_bytes);
    auto archive_sha = sha256_bytes(packed.data(), packed.size());
    auto original_sha = sha256_bytes(raw.data(), raw.size());
    PinnedCopy host_archive(packed);
    for (size_t i = 0; i < n; ++i) compressed[i] = static_cast<char*>(compact.get()) + offsets[i];
    upload(d_compressed, compressed);
    // Decode reads the lengths from the serialized index in the transferred blob itself.
    auto* indexed_lengths = reinterpret_cast<const size_t*>(static_cast<const char*>(compact.get()) + 16 + size_bytes);
    nv_check(decode_temp(n, CHUNK, dopt, &dtemp, raw.size()));
    DeviceBuffer d_scratch(dtemp);
    auto h2d = [&] {
        cuda_check(cudaMemcpyAsync(compact.get(), host_archive.get(), archive, cudaMemcpyHostToDevice, stream));
    };
    auto decode_once = [&] {
        nv_check(decode(static_cast<const void* const*>(d_compressed.get()), indexed_lengths,
                        static_cast<size_t*>(d_original.get()), static_cast<size_t*>(d_produced.get()), n,
                        d_scratch.get(), dtemp, static_cast<void**>(d_sink.get()), dopt,
                        static_cast<nvcompStatus_t*>(d_statuses.get()), stream));
    };
    std::string observed_sha;
    auto judge = [&] {
        cuda_check(cudaStreamSynchronize(stream));
        download(statuses, d_statuses);
        download(produced, d_produced);
        for (auto code : statuses) nv_check(code);
        if (produced != original) throw std::runtime_error("nvCOMP produced lengths differ");
        observed_sha = checked_digest(restored, raw.data(), raw.size());
        if (observed_sha != original_sha) throw std::runtime_error("SHA-256 differs");
    };
    h2d();
    decode_once();
    judge();
    auto resident = measure_full(stream, decode_once, judge);
    trunk_row(codec + "-vram", raw.size(), archive, dtemp, 0, 0, archive_sha, observed_sha, resident);
    auto transferred = measure_full(stream, [&] { h2d(); decode_once(); }, judge);
    trunk_row(codec + "-pinned-h2d-decode", raw.size(), archive, dtemp, 0, 0, archive_sha, observed_sha, transferred);
    cuda_check(cudaStreamDestroy(stream));
}

#define NVCOMP_CASE(Name, label) \
    run(label, raw, nvcompBatched##Name##CompressDefaultOpts, nvcompBatched##Name##DecompressDefaultOpts, \
        nvcompBatched##Name##CompressGetMaxOutputChunkSize, nvcompBatched##Name##CompressGetTempSizeAsync, \
        nvcompBatched##Name##DecompressGetTempSizeAsync, nvcompBatched##Name##CompressAsync, \
        nvcompBatched##Name##DecompressAsync)

int main(int argc, char** argv) {
    if (argc != 2) {
        std::cerr << "usage: trunk_nv_gpu ORIGINAL\n";
        return 2;
    }
    try {
        std::cout << std::setprecision(10);
        auto raw = read(argv[1]);
        NVCOMP_CASE(Zstd, "nvcomp-zstd");
        NVCOMP_CASE(LZ4, "nvcomp-lz4");
        NVCOMP_CASE(ANS, "nvcomp-ans");
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}
