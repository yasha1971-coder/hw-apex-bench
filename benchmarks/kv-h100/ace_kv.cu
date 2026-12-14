#include "aceapex_gpu.h"
#include "gpu_common.cuh"

#include <array>
#include <limits>

constexpr size_t frame_bytes = 128 * 1024;
constexpr size_t index_bytes = 40;
using Plan = std::unique_ptr<aceapex_gpu_plan, decltype(&aceapex_gpu_plan_destroy)>;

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

static Plan make_plan(const char* data, size_t bytes, size_t output) {
    Plan plan(aceapex_gpu_plan_create(data, bytes, 0), aceapex_gpu_plan_destroy);
    if (!plan || aceapex_gpu_output_bytes(plan.get()) != output)
        throw std::runtime_error("ACEAPEX open plan rejected");
    return plan;
}

template <typename Work, typename Judge>
static void sample(const char* path, size_t raw, size_t stored, size_t transfer, const Stream& stream,
                   Work work, Judge judge) {
    Event begin, end;
    auto timed = [&] {
        cuda_check(cudaEventRecord(begin.handle, stream.handle));
        work();
        cuda_check(cudaEventRecord(end.handle, stream.handle));
        cuda_check(cudaEventSynchronize(end.handle));
        float elapsed = 0;
        cuda_check(cudaEventElapsedTime(&elapsed, begin.handle, end.handle));
        if (!(elapsed > 0) || !std::isfinite(elapsed)) throw std::runtime_error("invalid CUDA sample");
        return elapsed;
    };
    double warm = 0;
    do { warm += timed(); } while (warm < 250);
    judge();
    std::array<std::vector<double>, 2> groups;
    for (char group : std::string("ABBAAB")) {
        groups[group - 'A'].push_back(timed());
        judge();
    }
    std::cout << "{\"codec\":\"aceapex-open-12\",\"path\":\"" << path
              << "\",\"raw_bytes\":" << raw << ",\"stored_bytes\":" << stored
              << ",\"transfer_bytes\":" << transfer << ",\"byte_equal\":true";
    for (size_t group = 0; group < groups.size(); ++group) {
        std::cout << (group ? ",\"b_ms\":[" : ",\"a_ms\":[");
        for (size_t i = 0; i < groups[group].size(); ++i)
            std::cout << (i ? "," : "") << groups[group][i];
        std::cout << "]";
    }
    std::cout << "}\n";
}

static void run_whole(const std::vector<char>& raw, std::vector<char> archive) {
    auto plan = make_plan(archive.data(), archive.size(), raw.size());
    archive[0] ^= 1;
    Plan invalid(aceapex_gpu_plan_create(archive.data(), archive.size(), 0), aceapex_gpu_plan_destroy);
    if (invalid) throw std::runtime_error("altered ACEAPEX header passed the negative control");
    archive[0] ^= 1;
    const auto range_offset = (raw.size() / frame_bytes / 2) * frame_bytes;
    DeviceBuffer source(archive.size()), output(raw.size()), range(frame_bytes), status(sizeof(int));
    DeviceBuffer workspace(std::max(aceapex_gpu_temp_bytes(plan.get()),
                                    aceapex_gpu_range_temp_bytes(plan.get(), frame_bytes)));
    const PinnedCopy pinned(archive);
    const Stream stream;
    auto transfer = [&] {
        cuda_check(cudaMemcpyAsync(source.get(), pinned.get(), archive.size(),
                                   cudaMemcpyHostToDevice, stream.handle));
    };
    auto decode = [&](unsigned flags) {
        if (aceapex_gpu_decompress_async(plan.get(), source.get(), output.get(), workspace.get(),
                                         status.status(), flags, stream.handle))
            throw std::runtime_error("ACEAPEX whole decode launch failed");
    };
    auto whole_judge = [&] { check_status(status); exact(output, raw.data(), raw.size()); };
    transfer();
    decode(ACEAPEX_GPU_VERIFY_XXH3);
    cuda_check(cudaStreamSynchronize(stream.handle));
    whole_judge();
    sample("whole-resident", raw.size(), archive.size(), 0, stream, [&] { decode(0); }, whole_judge);
    sample("whole-pinned-h2d", raw.size(), archive.size(), archive.size(), stream,
           [&] { transfer(); decode(0); }, whole_judge);
    sample("whole-range-resident", frame_bytes, archive.size(), 0, stream, [&] {
        if (aceapex_gpu_decompress_range_async(plan.get(), source.get(), range_offset, frame_bytes, range.get(),
                                               workspace.get(), status.status(), stream.handle))
            throw std::runtime_error("ACEAPEX range decode launch failed");
    }, [&] { check_status(status); exact(range, raw.data() + range_offset, frame_bytes); });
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
    if (argc != 4) return 2;
    try {
        const auto raw = read(argv[1]);
        if (raw.size() % frame_bytes) throw std::runtime_error("invalid KV geometry");
        std::cout << std::setprecision(10);
        if (std::strcmp(argv[2], "-")) run_whole(raw, read(argv[2]));
        if (std::strcmp(argv[3], "-")) run_batch(raw, read(argv[3]));
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
