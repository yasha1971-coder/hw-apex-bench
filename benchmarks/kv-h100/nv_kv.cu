#include "../gpu-vram/gpu_common.cuh"

#include <array>
#include <limits>
#include <nvcomp/ans.h>
#include <nvcomp/gdeflate.h>
#include <nvcomp/zstd.h>

namespace {

constexpr size_t frame_bytes = 128 * 1024;
constexpr size_t payload_alignment = 256;

struct IndexEntry {
    uint64_t packed_offset;
    uint64_t compressed_bytes;
    uint64_t raw_offset;
    uint64_t raw_bytes;
    uint64_t reserved;
};
static_assert(sizeof(IndexEntry) == 40);

class Stream {
public:
    Stream() { cuda_check(cudaStreamCreate(&value)); }
    ~Stream() { cudaStreamDestroy(value); }
    Stream(const Stream&) = delete;
    Stream& operator=(const Stream&) = delete;
    cudaStream_t value = nullptr;
};

class Event {
public:
    Event() { cuda_check(cudaEventCreate(&value)); }
    ~Event() { cudaEventDestroy(value); }
    Event(const Event&) = delete;
    Event& operator=(const Event&) = delete;
    cudaEvent_t value = nullptr;
};

class PinnedBuffer {
public:
    explicit PinnedBuffer(size_t bytes) { cuda_check(cudaMallocHost(&data, bytes)); }
    ~PinnedBuffer() { cudaFreeHost(data); }
    PinnedBuffer(const PinnedBuffer&) = delete;
    PinnedBuffer& operator=(const PinnedBuffer&) = delete;
    void* data = nullptr;
};

void nv_check(nvcompStatus_t code) {
    if (code != nvcompSuccess)
        throw std::runtime_error("nvCOMP status " + std::to_string(code));
}

size_t align_payload(size_t bytes) {
    if (bytes > std::numeric_limits<size_t>::max() - payload_alignment + 1)
        throw std::runtime_error("nvCOMP packed size overflow");
    return (bytes + payload_alignment - 1) & ~(payload_alignment - 1);
}

template <typename T>
void upload(const DeviceBuffer& device, const std::vector<T>& host) {
    cuda_check(cudaMemcpy(device.get(), host.data(), host.size() * sizeof(T), cudaMemcpyHostToDevice));
}

template <typename T>
void download(std::vector<T>& host, const DeviceBuffer& device) {
    cuda_check(cudaMemcpy(host.data(), device.get(), host.size() * sizeof(T), cudaMemcpyDeviceToHost));
}

__global__ void pack_payloads(char* packed, const char* scratch_slots, size_t stride,
                              const IndexEntry* entries) {
    const size_t frame = blockIdx.x;
    const auto entry = entries[frame];
    for (size_t pos = threadIdx.x; pos < entry.compressed_bytes; pos += blockDim.x)
        packed[entry.packed_offset + pos] = scratch_slots[frame * stride + pos];
}

void print_samples(const std::array<double, 3>& samples) {
    std::cout << '[' << samples[0] << ',' << samples[1] << ',' << samples[2] << ']';
}

template <typename C, typename D, typename MaxOutput, typename CT, typename DT, typename Enc, typename Dec>
void run(const char* codec, const std::vector<char>& raw, C copt, D dopt, MaxOutput max_output,
         CT compress_temp, DT decode_temp, Enc encode, Dec decode) {
    const auto frames = raw.size() / frame_bytes;
    if (frames > static_cast<size_t>(std::numeric_limits<int>::max()))
        throw std::runtime_error("too many frames for the pack kernel");
    const auto index_bytes = frames * sizeof(IndexEntry);
    const auto size_bytes = frames * sizeof(size_t);
    const auto pointer_bytes = frames * sizeof(void*);
    const auto status_bytes = frames * sizeof(nvcompStatus_t);
    Stream stream;
    DeviceBuffer input(raw.size()), output(raw.size()), d_source(pointer_bytes), d_sink(pointer_bytes),
                 d_compressed(pointer_bytes), d_original(size_bytes), d_lengths(size_bytes),
                 d_produced(size_bytes), d_statuses(status_bytes), d_index(index_bytes);
    cuda_check(cudaMemcpy(input.get(), raw.data(), raw.size(), cudaMemcpyHostToDevice));

    size_t max_bytes = 0;
    nv_check(max_output(frame_bytes, copt, &max_bytes));
    const auto stride = align_payload(max_bytes);
    if (!stride || stride > std::numeric_limits<size_t>::max() / frames)
        throw std::runtime_error("invalid nvCOMP output capacity");
    std::vector<void*> source(frames), sink(frames), compressed(frames);
    const std::vector<size_t> original(frames, frame_bytes);
    std::vector<size_t> lengths(frames), produced(frames);
    std::vector<nvcompStatus_t> statuses(frames);
    DeviceBuffer slots(stride * frames);
    for (size_t i = 0; i < frames; ++i) {
        source[i] = static_cast<char*>(input.get()) + i * frame_bytes;
        sink[i] = static_cast<char*>(output.get()) + i * frame_bytes;
        compressed[i] = static_cast<char*>(slots.get()) + i * stride;
    }
    upload(d_source, source);
    upload(d_sink, sink);
    upload(d_compressed, compressed);
    upload(d_original, original);
    size_t encode_scratch_bytes = 0;
    nv_check(compress_temp(frames, frame_bytes, copt, &encode_scratch_bytes, raw.size(), stream.value));
    {
        DeviceBuffer scratch(encode_scratch_bytes);
        nv_check(encode(static_cast<const void* const*>(d_source.get()), static_cast<size_t*>(d_original.get()),
                        frame_bytes, frames, scratch.get(), encode_scratch_bytes, static_cast<void**>(d_compressed.get()),
                        static_cast<size_t*>(d_lengths.get()), copt, static_cast<nvcompStatus_t*>(d_statuses.get()),
                        stream.value));
        cuda_check(cudaStreamSynchronize(stream.value));
        download(lengths, d_lengths);
        download(statuses, d_statuses);
    }

    size_t packed_bytes = align_payload(index_bytes);
    size_t payload_bytes = 0;
    std::vector<IndexEntry> entries(frames);
    for (size_t i = 0; i < frames; ++i) {
        nv_check(statuses[i]);
        if (!lengths[i] || lengths[i] > max_bytes || lengths[i] > std::numeric_limits<size_t>::max() - packed_bytes)
            throw std::runtime_error("invalid nvCOMP compressed frame size");
        entries[i] = {packed_bytes, lengths[i], i * frame_bytes, frame_bytes, 0};
        packed_bytes = align_payload(packed_bytes + lengths[i]);
        payload_bytes += lengths[i];
    }
    DeviceBuffer packed(packed_bytes);
    cuda_check(cudaMemsetAsync(packed.get(), 0, packed_bytes, stream.value));
    upload(d_index, entries);
    cuda_check(cudaMemcpyAsync(packed.get(), d_index.get(), index_bytes, cudaMemcpyDeviceToDevice, stream.value));
    pack_payloads<<<static_cast<unsigned>(frames), 256, 0, stream.value>>>(
        static_cast<char*>(packed.get()), static_cast<const char*>(slots.get()), stride,
        static_cast<const IndexEntry*>(d_index.get()));
    cuda_check(cudaGetLastError());
    cuda_check(cudaStreamSynchronize(stream.value));
    for (size_t i = 0; i < frames; ++i)
        compressed[i] = static_cast<char*>(packed.get()) + entries[i].packed_offset;
    upload(d_compressed, compressed);
    PinnedBuffer pinned(packed_bytes);
    cuda_check(cudaMemcpy(pinned.data, packed.get(), packed_bytes, cudaMemcpyDeviceToHost));

    size_t scratch_bytes = 0;
    nv_check(decode_temp(frames, frame_bytes, dopt, &scratch_bytes, raw.size(), stream.value));
    DeviceBuffer scratch(scratch_bytes);
    const auto decode_once = [&] {
        nv_check(decode(static_cast<const void* const*>(d_compressed.get()), static_cast<size_t*>(d_lengths.get()),
                        static_cast<size_t*>(d_original.get()), static_cast<size_t*>(d_produced.get()), frames,
                        scratch.get(), scratch_bytes, static_cast<void**>(d_sink.get()), dopt,
                        static_cast<nvcompStatus_t*>(d_statuses.get()), stream.value));
    };
    const auto verify = [&] {
        download(statuses, d_statuses);
        download(produced, d_produced);
        for (const auto status : statuses)
            nv_check(status);
        if (produced != original)
            throw std::runtime_error("nvCOMP decoded frame sizes differ");
        exact(output, raw.data(), raw.size());
    };
    const auto test_path = [&](const char* path, bool transfer) {
        const auto work = [&] {
            if (transfer)
                cuda_check(cudaMemcpyAsync(packed.get(), pinned.data, packed_bytes, cudaMemcpyHostToDevice, stream.value));
            decode_once();
        };
        measure(stream.value, work, 0);
        verify();
        Event start, stop;
        std::array<double, 3> a{}, b{};
        size_t ia = 0, ib = 0;
        for (const char group : std::array{'A', 'B', 'B', 'A', 'A', 'B'}) {
            cuda_check(cudaMemsetAsync(output.get(), 0xA5, raw.size(), stream.value));
            cuda_check(cudaMemsetAsync(d_produced.get(), 0, size_bytes, stream.value));
            cuda_check(cudaMemsetAsync(d_statuses.get(), 0xFF, status_bytes, stream.value));
            if (transfer)
                cuda_check(cudaMemsetAsync(packed.get(), 0xA5, packed_bytes, stream.value));
            cuda_check(cudaEventRecord(start.value, stream.value));
            work();
            cuda_check(cudaEventRecord(stop.value, stream.value));
            cuda_check(cudaEventSynchronize(stop.value));
            float milliseconds = 0;
            cuda_check(cudaEventElapsedTime(&milliseconds, start.value, stop.value));
            if (!std::isfinite(milliseconds) || milliseconds <= 0)
                throw std::runtime_error("invalid nvCOMP sample time");
            verify();
            if (group == 'A')
                a.at(ia++) = milliseconds;
            else
                b.at(ib++) = milliseconds;
        }
        std::cout << "{\"codec\":\"" << codec << "\",\"path\":\"" << path << "\",\"raw_bytes\":" << raw.size()
                  << ",\"frames\":" << frames << ",\"frame_bytes\":" << frame_bytes
                  << ",\"payload_bytes\":" << payload_bytes << ",\"index_bytes\":" << index_bytes
                  << ",\"stored_bytes\":" << payload_bytes + index_bytes
                  << ",\"transfer_bytes\":" << (transfer ? packed_bytes : 0) << ",\"scratch_bytes\":" << scratch_bytes
                  << ",\"byte_equal\":true,\"order\":\"ABBAAB\",\"a_ms\":";
        print_samples(a);
        std::cout << ",\"b_ms\":";
        print_samples(b);
        std::cout << "}\n";
    };
    test_path("resident", false);
    test_path("pinned-h2d-decode", true);
}

#define RUN_NVCOMP(Name, label) \
    run(label, raw, nvcompBatched##Name##CompressDefaultOpts, nvcompBatched##Name##DecompressDefaultOpts, \
        nvcompBatched##Name##CompressGetMaxOutputChunkSize, nvcompBatched##Name##CompressGetTempSize, \
        nvcompBatched##Name##DecompressGetTempSize, nvcompBatched##Name##CompressAsync, \
        nvcompBatched##Name##DecompressAsync)

}  // namespace

int main(int argc, char** argv) {
    if (argc != 2) {
        std::cerr << "usage: nv_kv SPLIT_FRAME_FILE\n";
        return 2;
    }
    try {
        const auto raw = read(argv[1]);
        if (raw.size() % frame_bytes)
            throw std::runtime_error("input must be a whole number of 128 KiB split frames");
        std::cout << std::setprecision(10);
        RUN_NVCOMP(Zstd, "nvCOMP Zstd");
        RUN_NVCOMP(ANS, "nvCOMP ANS");
        RUN_NVCOMP(Gdeflate, "nvCOMP GDeflate");
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
