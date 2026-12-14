#include "aceapex_gpu.h"
#include "gpu_common.cuh"

#include <array>
#include <chrono>

constexpr size_t frame_bytes = 128 * 1024;
constexpr size_t index_bytes = 40;
constexpr size_t checksum_offset = 28;  // ACEPX2 v2 header: FORMAT_ACEPX2.md §1.1
using Plan = std::unique_ptr<aceapex_gpu_plan, decltype(&aceapex_gpu_plan_destroy)>;
using Clock = std::chrono::steady_clock;

struct Stream {
    cudaStream_t handle{};
    Stream() { cuda_check(cudaStreamCreateWithFlags(&handle, cudaStreamNonBlocking)); }
    ~Stream() { cudaStreamDestroy(handle); }
    Stream(const Stream&) = delete;
};

struct Event {
    cudaEvent_t handle{};
    explicit Event(unsigned flags = cudaEventDefault) { cuda_check(cudaEventCreateWithFlags(&handle, flags)); }
    ~Event() { cudaEventDestroy(handle); }
    Event(const Event&) = delete;
};

static double milliseconds_since(Clock::time_point start) {
    return std::chrono::duration<double, std::milli>(Clock::now() - start).count();
}

static Plan make_plan(const char* data, size_t bytes, size_t output, double* host_ms = nullptr) {
    const auto start = host_ms ? Clock::now() : Clock::time_point{};
    Plan plan(aceapex_gpu_plan_create(data, bytes, 0), aceapex_gpu_plan_destroy);
    if (host_ms) *host_ms = milliseconds_since(start);
    if (!plan || aceapex_gpu_output_bytes(plan.get()) != output)
        throw std::runtime_error("ACEAPEX open plan rejected");
    return plan;
}

struct Geometry {
    uint32_t block_bytes;
    uint32_t blocks;
};

static uint64_t little_endian(const char* bytes, size_t count) {
    uint64_t value = 0;
    for (size_t i = 0; i < count; ++i)
        value |= static_cast<uint64_t>(static_cast<unsigned char>(bytes[i])) << (8 * i);
    return value;
}

static Geometry archive_geometry(const std::vector<char>& archive, size_t raw_bytes) {
    constexpr size_t header_bytes = 68;
    constexpr size_t table_entry_bytes = 64;
    const char* data = archive.data();
    if (archive.size() < header_bytes || std::memcmp(data, "ACEPX2\0\0", 8)
        || little_endian(data + 8, 4) != 2 || little_endian(data + 12, 8) != raw_bytes)
        throw std::runtime_error("unexpected ACEPX2 v2 header");
    const auto block_bytes = static_cast<uint32_t>(little_endian(data + 20, 4));
    const auto blocks = static_cast<uint32_t>(little_endian(data + 24, 4));
    if (!raw_bytes || !block_bytes || block_bytes > (64u << 20)
        || blocks != 1 + (raw_bytes - 1) / block_bytes
        || blocks > (archive.size() - header_bytes) / table_entry_bytes)
        throw std::runtime_error("invalid ACEPX2 block geometry");
    size_t remaining = archive.size() - header_bytes - static_cast<size_t>(blocks) * table_entry_bytes;
    for (size_t field = 36; field < header_bytes; field += 8) {
        const uint64_t stream_bytes = little_endian(data + field, 8);
        if (stream_bytes > remaining) throw std::runtime_error("ACEPX2 stream exceeds archive");
        remaining -= static_cast<size_t>(stream_bytes);
    }
    return {block_bytes, blocks};
}

struct RangeDetails {
    uint32_t block_bytes;
    uint32_t blocks_touched;
    size_t request_offset;
    uint64_t block_output_bytes;
    uint64_t archive_window_offset;
    uint64_t archive_window_bytes;
};

static RangeDetails range_details(const std::vector<char>& archive, const Geometry& geometry,
                                  size_t raw_bytes, size_t offset, size_t length) {
    if (!length || offset >= raw_bytes || length > raw_bytes - offset)
        throw std::runtime_error("invalid comparison range");
    const auto first = static_cast<uint32_t>(offset / geometry.block_bytes);
    const auto after = static_cast<uint32_t>(1 + (offset + length - 1) / geometry.block_bytes);
    const uint64_t block_output = std::min<uint64_t>(raw_bytes, uint64_t(after) * geometry.block_bytes)
                                - uint64_t(first) * geometry.block_bytes;
    if (after > geometry.blocks) throw std::runtime_error("invalid comparison block range");
    // The public block-plan API supplies a containing, potentially gapped archive window.
    // It gives the size of one contiguous transfer, not the GPU's memory traffic or chunk count.
    const Plan partial(aceapex_gpu_plan_create_blocks(archive.data(), archive.size(), first, after, 0),
                       aceapex_gpu_plan_destroy);
    uint64_t lo = 0, hi = 0;
    if (!partial || aceapex_gpu_output_bytes(partial.get()) != block_output
        || aceapex_gpu_plan_input_window(partial.get(), &lo, &hi) || hi < lo || hi > archive.size())
        throw std::runtime_error("ACEAPEX block plan did not report a valid archive window");
    return {geometry.block_bytes, after - first, offset, block_output, lo, hi - lo};
}

template <typename Work, typename Judge>
static void sample(const char* path, size_t raw, size_t stored, size_t transfer, const Stream& stream,
                   Work work, Judge judge, const RangeDetails* details = nullptr) {
    Event begin, end;
    auto timed = [&](double* host_ms = nullptr) {
        cuda_check(cudaEventRecord(begin.handle, stream.handle));
        const auto start = host_ms ? Clock::now() : Clock::time_point{};
        work();
        cuda_check(cudaEventRecord(end.handle, stream.handle));
        cuda_check(cudaEventSynchronize(end.handle));
        if (host_ms) *host_ms = milliseconds_since(start);
        float elapsed = 0;
        cuda_check(cudaEventElapsedTime(&elapsed, begin.handle, end.handle));
        if (!(elapsed > 0) || !std::isfinite(elapsed)) throw std::runtime_error("invalid CUDA sample");
        return elapsed;
    };
    double warm = 0;
    do { warm += timed(); } while (warm < 250);
    judge();
    std::array<std::vector<double>, 2> groups;
    std::array<std::vector<double>, 2> host_groups;
    for (char group : std::string("ABBAAB")) {
        double host_ms = 0;
        groups[group - 'A'].push_back(timed(details ? &host_ms : nullptr));
        if (details) {
            if (!(host_ms > 0) || !std::isfinite(host_ms)) throw std::runtime_error("invalid host sample");
            host_groups[group - 'A'].push_back(host_ms);
        }
        judge();
    }
    std::cout << "{\"codec\":\"aceapex-open-12\",\"path\":\"" << path
              << "\",\"raw_bytes\":" << raw << ",\"stored_bytes\":" << stored
              << ",\"transfer_bytes\":" << transfer << ",\"byte_equal\":true";
    auto write_group = [](const char* name, const std::vector<double>& samples) {
        std::cout << ",\"" << name << "\":[";
        for (size_t i = 0; i < samples.size(); ++i) std::cout << (i ? "," : "") << samples[i];
        std::cout << "]";
    };
    write_group("a_ms", groups[0]);
    write_group("b_ms", groups[1]);
    if (details) {
        write_group("host_a_ms", host_groups[0]);
        write_group("host_b_ms", host_groups[1]);
        std::cout << ",\"request_offset\":" << details->request_offset
                  << ",\"archive_block_bytes\":" << details->block_bytes
                  << ",\"blocks_touched\":" << details->blocks_touched
                  << ",\"block_output_bytes\":" << details->block_output_bytes
                  << ",\"archive_window_offset\":" << details->archive_window_offset
                  << ",\"archive_window_bytes\":" << details->archive_window_bytes;
    }
    std::cout << "}\n";
}

static void run_whole(const std::vector<char>& raw, std::vector<char> archive, bool detailed) {
    constexpr size_t small_range = 16 * 1024;
    const auto archive_bytes = archive.size();
    const auto range_offset = (raw.size() / frame_bytes / 2) * frame_bytes;
    const auto geometry = detailed ? archive_geometry(archive, raw.size()) : Geometry{};
    double host_plan_ms = 0;
    auto plan = make_plan(archive.data(), archive_bytes, raw.size(), detailed ? &host_plan_ms : nullptr);
    archive[0] ^= 1;
    Plan invalid(aceapex_gpu_plan_create(archive.data(), archive.size(), 0), aceapex_gpu_plan_destroy);
    if (invalid) throw std::runtime_error("altered ACEAPEX header passed the negative control");
    archive[0] ^= 1;
    const auto small = detailed ? range_details(archive, geometry, raw.size(), range_offset, small_range) : RangeDetails{};
    const auto large = detailed ? range_details(archive, geometry, raw.size(), range_offset, frame_bytes) : RangeDetails{};
    DeviceBuffer source(archive_bytes), output(raw.size()), range(frame_bytes), status(sizeof(int));
    DeviceBuffer workspace(std::max(aceapex_gpu_temp_bytes(plan.get()),
                                    aceapex_gpu_range_temp_bytes(plan.get(), frame_bytes)));
    const PinnedCopy pinned(archive);
    const Stream stream;
    auto transfer = [&] {
        cuda_check(cudaMemcpyAsync(source.get(), pinned.get(), archive_bytes,
                                   cudaMemcpyHostToDevice, stream.handle));
    };
    auto decode = [&](const Plan& active_plan, unsigned flags) {
        if (aceapex_gpu_decompress_async(active_plan.get(), source.get(), output.get(), workspace.get(),
                                         status.status(), flags, stream.handle))
            throw std::runtime_error("ACEAPEX whole decode launch failed");
    };
    auto whole_judge = [&] { check_status(status); exact(output, raw.data(), raw.size()); };
    transfer();
    if (detailed) {
        cuda_check(cudaStreamSynchronize(stream.handle));
        archive[checksum_offset] ^= 1;
        const auto wrong_hash = make_plan(archive.data(), archive_bytes, raw.size());
        auto* device_hash = static_cast<char*>(source.get()) + checksum_offset;
        cuda_check(cudaMemcpy(device_hash, archive.data() + checksum_offset, 1, cudaMemcpyHostToDevice));
        decode(wrong_hash, ACEAPEX_GPU_VERIFY_XXH3);
        cuda_check(cudaStreamSynchronize(stream.handle));
        int code = 0;
        cuda_check(cudaMemcpy(&code, status.get(), sizeof(code), cudaMemcpyDeviceToHost));
        if (code != ACEAPEX_GPU_STATUS_HASH)
            throw std::runtime_error("ACEAPEX checksum negative control did not return HASH");
        archive[checksum_offset] ^= 1;
        cuda_check(cudaMemcpy(device_hash, archive.data() + checksum_offset, 1, cudaMemcpyHostToDevice));
    }
    std::vector<char>().swap(archive);  // The pinned buffer already contains the archive.
    decode(plan, ACEAPEX_GPU_VERIFY_XXH3);
    cuda_check(cudaStreamSynchronize(stream.handle));
    whole_judge();
    if (detailed) {
        if (!(host_plan_ms > 0) || !std::isfinite(host_plan_ms)) throw std::runtime_error("invalid host plan time");
        std::cout << "{\"codec\":\"aceapex-open-12\",\"path\":\"whole-plan\",\"raw_bytes\":" << raw.size()
                  << ",\"stored_bytes\":" << archive_bytes << ",\"archive_block_bytes\":" << geometry.block_bytes
                  << ",\"archive_blocks\":" << geometry.blocks << ",\"host_plan_ms\":" << host_plan_ms
                  << ",\"header_corruption_rejected\":true,\"wrong_checksum_rejected\":true,\"byte_equal\":true}\n";
    }
    sample("whole-resident", raw.size(), archive_bytes, 0, stream, [&] { decode(plan, 0); }, whole_judge);
    sample("whole-pinned-h2d", raw.size(), archive_bytes, archive_bytes, stream,
           [&] { transfer(); decode(plan, 0); }, whole_judge);
    auto measure_range = [&](const char* path, size_t length, const RangeDetails* details) {
        sample(path, length, archive_bytes, 0, stream, [&] {
            if (aceapex_gpu_decompress_range_async(plan.get(), source.get(), range_offset, length, range.get(),
                                                   workspace.get(), status.status(), stream.handle))
                throw std::runtime_error("ACEAPEX range decode launch failed");
        }, [&] { check_status(status); exact(range, raw.data() + range_offset, length); }, details);
    };
    if (detailed) measure_range("whole-range16k-resident", small_range, &small);
    measure_range("whole-range-resident", frame_bytes, detailed ? &large : nullptr);
}

static size_t align256(size_t bytes) {
    return (bytes + 255) & ~size_t(255);
}

static void run_batch(const std::vector<char>& raw, const std::vector<char>& pack) {
    constexpr size_t lanes = 8;
    const auto frames = raw.size() / frame_bytes;
    const auto sizes_bytes = frames * sizeof(uint64_t);
    if (pack.size() <= sizes_bytes) throw std::runtime_error("missing ACEAPEX frames");
    std::vector<uint64_t> lengths(frames);
    std::memcpy(lengths.data(), pack.data(), sizes_bytes);
    std::vector<size_t> positions;
    std::vector<char> aligned(frames * index_bytes);
    std::vector<Plan> plans;
    size_t cursor = sizes_bytes, scratch = 0;
    for (uint64_t length : lengths) {
        if (!length || length > pack.size() - cursor) throw std::runtime_error("invalid ACEAPEX frame size");
        plans.push_back(make_plan(pack.data() + cursor, static_cast<size_t>(length), frame_bytes));
        scratch = std::max(scratch, aceapex_gpu_temp_bytes(plans.back().get()));
        aligned.resize(align256(aligned.size()));
        positions.push_back(aligned.size());
        aligned.insert(aligned.end(), pack.begin() + cursor, pack.begin() + cursor + length);
        cursor += length;
    }
    if (cursor != pack.size()) throw std::runtime_error("bytes after last ACEAPEX frame");
    const size_t logical_stored = pack.size() - sizes_bytes + frames * index_bytes;
    scratch = align256(std::max(scratch, size_t(1)));
    DeviceBuffer source(aligned.size()), output(raw.size()), workspace(scratch * lanes), status(frames * sizeof(int));
    const PinnedCopy pinned(aligned);
    const Stream master;
    std::array<Stream, lanes> workers;
    std::array<Event, lanes> finished;
    const Event ready(cudaEventDisableTiming);
    cudaGraph_t graph = nullptr;
    cudaGraphExec_t exec = nullptr;
    auto transfer = [&] {
        cuda_check(cudaMemcpyAsync(source.get(), pinned.get(), aligned.size(),
                                   cudaMemcpyHostToDevice, master.handle));
    };
    transfer();
    cuda_check(cudaStreamSynchronize(master.handle));
    cuda_check(cudaStreamBeginCapture(master.handle, cudaStreamCaptureModeGlobal));
    cuda_check(cudaEventRecord(ready.handle, master.handle));
    for (size_t lane = 0; lane < lanes; ++lane) {
        auto stream = workers[lane].handle;
        cuda_check(cudaStreamWaitEvent(stream, ready.handle, 0));
        for (size_t i = lane; i < frames; i += lanes) {
            if (aceapex_gpu_decompress_async(plans[i].get(), static_cast<char*>(source.get()) + positions[i],
                    static_cast<char*>(output.get()) + frame_bytes * i,
                    static_cast<char*>(workspace.get()) + scratch * lane, status.status() + i, 0, stream))
                throw std::runtime_error("ACEAPEX frame graph capture failed");
        }
        cuda_check(cudaEventRecord(finished[lane].handle, stream));
        cuda_check(cudaStreamWaitEvent(master.handle, finished[lane].handle, 0));
    }
    cuda_check(cudaStreamEndCapture(master.handle, &graph));
    cuda_check(cudaGraphInstantiateWithFlags(&exec, graph, 0));
    auto judge = [&] {
        std::vector<int> flags(frames);
        cuda_check(cudaMemcpy(flags.data(), status.get(), frames * sizeof(int), cudaMemcpyDeviceToHost));
        if (std::any_of(flags.begin(), flags.end(), [](int flag) { return flag != 0; }))
            throw std::runtime_error("ACEAPEX frame GPU status failure");
        exact(output, raw.data(), raw.size());
    };
    auto decode = [&] { cuda_check(cudaGraphLaunch(exec, master.handle)); };
    sample("frames-graph-resident", raw.size(), logical_stored, 0, master, decode, judge);
    sample("frames-graph-pinned-h2d", raw.size(), logical_stored, aligned.size(), master,
           [&] { transfer(); decode(); }, judge);
    cuda_check(cudaGraphExecDestroy(exec));
    cuda_check(cudaGraphDestroy(graph));
}

int main(int argc, char** argv) {
    const bool detailed = argc == 5 && !std::strcmp(argv[4], "--range-details");
    if (argc != 4 && !detailed) return 2;
    try {
        const auto raw = read(argv[1]);
        if (raw.size() % frame_bytes) throw std::runtime_error("invalid KV geometry");
        std::cout << std::setprecision(10);
        if (detailed && !std::strcmp(argv[2], "-")) throw std::runtime_error("--range-details needs an archive");
        if (std::strcmp(argv[2], "-")) run_whole(raw, read(argv[2]), detailed);
        if (std::strcmp(argv[3], "-")) run_batch(raw, read(argv[3]));
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
