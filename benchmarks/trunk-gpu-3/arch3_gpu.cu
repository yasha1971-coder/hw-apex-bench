#include "aceapex_gpu.h"
#include "trunk_gpu_common.cuh"
#include <cstdlib>

static void check_call(int result) {
    if (result != ACEAPEX_GPU_OK)
        throw std::runtime_error("ACEAPEX GPU call returned " + std::to_string(result));
}

using Plan = std::unique_ptr<aceapex_gpu_plan, decltype(&aceapex_gpu_plan_destroy)>;

// A fresh validated plan for the actual mutated bytes, so corrupted tables
// never reuse the unmodified host descriptors. Run outside all speed timers.
static void corruption_controls(std::vector<char>& archive, const std::vector<char>& original) {
    DeviceBuffer input(archive.size()), output(original.size()), status(sizeof(int));
    cudaStream_t stream;
    cuda_check(cudaStreamCreate(&stream));
    std::vector<size_t> positions{0, 28}; // magic and whole-output XXH3, respectively
    uint32_t blocks;
    std::memcpy(&blocks, archive.data() + 24, sizeof(blocks));
    const size_t payload_start = 68 + 64ULL * blocks;
    if (payload_start >= archive.size()) throw std::runtime_error("invalid payload start");
    // Spread 20 flips across the actual encoded streams, as in the handoff.
    const size_t start = std::max(payload_start, archive.size() / 2);
    for (unsigned i = 0; i < 20; ++i)
        positions.push_back(start + ((archive.size() - start - 1) * uint64_t(i)) / 19);
    for (size_t idx = 0; idx < positions.size(); ++idx) {
        const size_t pos = positions[idx];
        const unsigned mask = (idx < 2) ? 1 : (1u << (idx % 8));
        archive[pos] ^= char(mask);
        Plan damaged(aceapex_gpu_plan_create(archive.data(), archive.size(), ACEAPEX_GPU_VALIDATE_ZSTD),
                     aceapex_gpu_plan_destroy);
        const int plan_error = damaged ? 0 : aceapex_gpu_last_error();
        cuda_check(cudaMemcpy(input.get(), archive.data(), archive.size(), cudaMemcpyHostToDevice));
        archive[pos] ^= char(mask);
        const char* kind = idx == 0 ? "magic" : idx == 1 ? "xxh3" : "payload";
        if (damaged && aceapex_gpu_output_bytes(damaged.get()) != original.size())
            throw std::runtime_error("mutated plan changed output geometry");
        if (idx == 0 && damaged) throw std::runtime_error("corrupt magic accepted");
        if (idx == 1 && !damaged) throw std::runtime_error("XXH3 negative control failed before decode");
        std::cout << "{\"kind\":\"" << kind << "\",\"offset\":" << pos << ",\"xor_mask\":" << mask
                  << ",\"plan_error\":" << plan_error << ",\"verified\":";
        if (!damaged) {
            if (plan_error != ACEAPEX_GPU_E_ARCHIVE) throw std::runtime_error("mutation plan failure not an archive rejection");
            std::cout << "{\"outcome\":\"plan_rejected\"},\"unverified\":{\"outcome\":\"plan_rejected\"}}\n" << std::flush;
            continue;
        }
        DeviceBuffer scratch(aceapex_gpu_temp_bytes(damaged.get()));
        for (unsigned flags : {0u, ACEAPEX_GPU_NO_VERIFY}) {
            if (flags) std::cout << ",\"unverified\":";
            int device_status = -1;
            // API 2.4 bounded sync; timeout poisons context, no continuation.
            const int rc = aceapex_gpu_decompress_sync(damaged.get(), input.get(), output.get(), scratch.get(),
                                                       status.status(), flags, stream, 10000, &device_status);
            if (rc != ACEAPEX_GPU_OK && rc != ACEAPEX_GPU_E_STATUS) {
                // On timeout even cudaFree may block. Do not unwind a poisoned context.
                std::cerr << "Mutation decode transport failure/timeout: " << rc << std::endl;
                std::_Exit(3);
            }
            const char* outcome = "status_rejected";
            if (!rc) {
                if (device_status != 0) throw std::runtime_error("inconsistent mutation status");
                // An unchecked decoder is allowed to return different bytes; report its outcome.
                constexpr size_t chunk = 4 * 1024 * 1024;
                std::vector<char> host(std::min(original.size(), chunk));
                bool same = true;
                for (size_t off = 0; off < original.size(); off += chunk) {
                    const size_t n = std::min(chunk, original.size() - off);
                    cuda_check(cudaMemcpy(host.data(), static_cast<char*>(output.get()) + off, n, cudaMemcpyDeviceToHost));
                    if (std::memcmp(host.data(), original.data() + off, n)) { same = false; break; }
                }
                outcome = same ? "identical" : "wrong_bytes";
                if (!flags && !same) throw std::runtime_error("verified mutation returned wrong bytes");
            } else if (device_status <= 0) {
                throw std::runtime_error("mutation rejection without content status");
            }
            if (idx == 1 && ((!flags && (rc != ACEAPEX_GPU_E_STATUS || !(device_status & ACEAPEX_GPU_STATUS_HASH))) ||
                             (flags && std::string(outcome) != "identical")))
                throw std::runtime_error("XXH3 check toggle negative control failed");
            std::cout << "{\"outcome\":\"" << outcome << "\",\"rc\":" << rc << ",\"status\":" << device_status << '}';
        }
        std::cout << "}\n" << std::flush;
    }
    cuda_check(cudaStreamDestroy(stream));
}

static int compare(const std::vector<char>& archive, const std::vector<char>& original, bool smoke) {
    Plan plan(aceapex_gpu_plan_create(archive.data(), archive.size(), ACEAPEX_GPU_VALIDATE_ZSTD),
              aceapex_gpu_plan_destroy);
    if (!plan || aceapex_gpu_output_bytes(plan.get()) != original.size())
        throw std::runtime_error("ACEAPEX archive plan rejected: " + std::to_string(aceapex_gpu_last_error()));
    if (aceapex_gpu_version() != 20400) throw std::runtime_error("expected GPU ABI 2.4.0");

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
    decode(0); // whole XXH3 is the default from ABI 2.4
    judge();
    for (unsigned flags : {0u, ACEAPEX_GPU_NO_VERIFY}) {
        const std::string mode = flags ? "unverified" : "verified";
        if (smoke) {
            decode(flags);
            judge();
            h2d();
            decode(flags);
            judge();
            continue;
        }
        auto resident = measure_full(stream, [&] { decode(flags); }, judge);
        trunk_row("aceapex-vram-" + mode, original.size(), archive.size(), scratch, 0, 0,
                  archive_sha, observed_sha, resident);
        auto transferred = measure_full(stream, [&] { h2d(); decode(flags); }, judge);
        trunk_row("aceapex-pinned-h2d-decode-" + mode, original.size(), archive.size(), scratch, 0, 0,
                  archive_sha, observed_sha, transferred);
    }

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
        if (smoke) {
            for (uint64_t offset : {uint64_t(0), uint64_t(original.size() - read_bytes), uint64_t(16383)}) {
                extract(offset);
                cuda_check(cudaStreamSynchronize(stream));
                check_status(status);
                cuda_check(cudaMemcpy(host.data(), window.get(), read_bytes, cudaMemcpyDeviceToHost));
                if (std::memcmp(host.data(), original.data() + offset, read_bytes))
                    throw std::runtime_error("GPU smoke range differs from original bytes");
            }
            continue;
        }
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
    if (smoke) std::cout << "GPU_SMOKE_PASS\n";
    return 0;
}

int main(int argc, char** argv) {
    if (argc != 3 && argc != 4) {
        std::cerr << "usage: arch3_gpu ARCHIVE ORIGINAL [--smoke|--corruption]\n";
        return 2;
    }
    try {
        std::cout << std::setprecision(10);
        const std::string mode = argc == 4 ? argv[3] : "";
        if (mode == "--corruption") {
            auto archive = read(argv[1]);
            corruption_controls(archive, read(argv[2]));
            return 0;
        }
        if (!mode.empty() && mode != "--smoke") return 2;
        return compare(read(argv[1]), read(argv[2]), mode == "--smoke");
    } catch (const std::exception& e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}
