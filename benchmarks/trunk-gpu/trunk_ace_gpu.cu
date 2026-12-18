#include "aceapex_gpu.h"
#include "trunk_gpu_common.cuh"

static void check_call(int result) {
    if (result != ACEAPEX_GPU_OK)
        throw std::runtime_error("ACEAPEX GPU call returned " + std::to_string(result));
}

static int compare(const std::vector<char>& archive, const std::vector<char>& original) {
    using Plan = std::unique_ptr<aceapex_gpu_plan, decltype(&aceapex_gpu_plan_destroy)>;
    Plan plan(aceapex_gpu_plan_create(archive.data(), archive.size(), ACEAPEX_GPU_VALIDATE_ZSTD),
              aceapex_gpu_plan_destroy);
    if (!plan || aceapex_gpu_output_bytes(plan.get()) != original.size())
        throw std::runtime_error("ACEAPEX archive plan rejected: " + std::to_string(aceapex_gpu_last_error()));
    auto damaged = std::vector<char>(archive.begin(), archive.begin() + std::min<size_t>(archive.size(), 64));
    damaged.front() ^= 1;
    Plan invalid(aceapex_gpu_plan_create(damaged.data(), damaged.size(), 0), aceapex_gpu_plan_destroy);
    if (invalid) throw std::runtime_error("corrupt truncated header was accepted");
    std::cerr << "Negative corrupt header PASS; GPU ABI " << aceapex_gpu_version() << '\n';

    size_t scratch = aceapex_gpu_temp_bytes(plan.get());
    DeviceBuffer source(archive.size()), output(original.size()), temp(scratch), status(sizeof(int));
    PinnedCopy host_archive(archive);
    auto archive_sha = sha256_bytes(archive.data(), archive.size());
    auto original_sha = sha256_bytes(original.data(), original.size());
    cudaStream_t stream;
    cuda_check(cudaStreamCreate(&stream));
    auto h2d = [&] {
        cuda_check(cudaMemcpyAsync(source.get(), host_archive.get(), archive.size(), cudaMemcpyHostToDevice, stream));
    };
    auto decode = [&](unsigned flags) {
        check_call(aceapex_gpu_decompress_async(plan.get(), source.get(), output.get(), temp.get(),
                                               status.status(), flags, stream));
    };
    std::string observed_sha;
    auto judge = [&] {
        cuda_check(cudaStreamSynchronize(stream));
        check_status(status);
        observed_sha = checked_digest(output, original.data(), original.size());
        if (observed_sha != original_sha) throw std::runtime_error("SHA-256 differs");
    };
    h2d();
    decode(ACEAPEX_GPU_VERIFY_XXH3);
    judge();
    auto resident = measure_full(stream, [&] { decode(0); }, judge);
    trunk_row("aceapex-vram", original.size(), archive.size(), scratch, 0, 0,
              archive_sha, observed_sha, resident);
    auto transferred = measure_full(stream, [&] { h2d(); decode(0); }, judge);
    trunk_row("aceapex-pinned-h2d-decode", original.size(), archive.size(), scratch, 0, 0,
              archive_sha, observed_sha, transferred);

    // Native single-range call. Both A/A passes use the same offsets as the CPU.
    for (size_t read_bytes : {4096u, 65536u}) {
        if (original.size() < read_bytes) continue;  // Tiny smoke fixture may omit the larger range.
        size_t range_scratch = aceapex_gpu_range_temp_bytes(plan.get(), read_bytes);
        DeviceBuffer window(read_bytes), work(range_scratch);
        std::vector<char> host(read_bytes);
        auto extract = [&](uint64_t offset) {
            check_call(aceapex_gpu_decompress_range_async(plan.get(), source.get(), offset, read_bytes,
                                                         window.get(), work.get(), status.status(), stream));
        };
        std::vector<double> samples;
        constexpr unsigned count = 1000;
        std::string range_sha;
        for (unsigned repeat = 0; repeat < 2; ++repeat) {
            SHA256_CTX expected, actual;
            SHA256_Init(&expected);
            SHA256_Init(&actual);
            warmup(stream, [&] { extract(0); });
            for (unsigned i = 0; i < count; ++i) {
                uint64_t offset = (uint64_t(i) * UINT64_C(11400714819323198485) + UINT64_C(20261218))
                                  % (original.size() - read_bytes + 1);
                if (i == 0) offset = 0;
                else if (i == 1) offset = original.size() - read_bytes;
                samples.push_back(timed(stream, [&] { extract(offset); }));
                check_status(status);
                cuda_check(cudaMemcpy(host.data(), window.get(), read_bytes, cudaMemcpyDeviceToHost));
                if (std::memcmp(host.data(), original.data() + offset, read_bytes))
                    throw std::runtime_error("GPU range differs from original bytes");
                SHA256_Update(&expected, original.data() + offset, read_bytes);
                SHA256_Update(&actual, host.data(), read_bytes);
            }
            unsigned char expected_digest[SHA256_DIGEST_LENGTH], actual_digest[SHA256_DIGEST_LENGTH];
            SHA256_Final(expected_digest, &expected);
            SHA256_Final(actual_digest, &actual);
            auto answer = hex_digest(actual_digest);
            if (answer != hex_digest(expected_digest) || (repeat && answer != range_sha))
                throw std::runtime_error("GPU range aggregate SHA-256 differs");
            range_sha = answer;
        }
        trunk_row("aceapex-range-" + std::to_string(read_bytes), original.size(), archive.size(), range_scratch,
                  count, read_bytes, archive_sha, range_sha, samples);
    }
    cuda_check(cudaStreamDestroy(stream));
    return 0;
}

int main(int argc, char** argv) {
    if (argc != 3) {
        std::cerr << "usage: trunk_ace_gpu ARCHIVE ORIGINAL\n";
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
