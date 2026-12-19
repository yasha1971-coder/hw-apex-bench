#pragma once

#include "../gpu-vram/gpu_common.cuh"
#include <chrono>
#include <openssl/sha.h>
#include <sstream>
#include <string>

using Clock = std::chrono::steady_clock;

static std::string hex_digest(const unsigned char* digest) {
    std::ostringstream text;
    for (size_t i = 0; i < SHA256_DIGEST_LENGTH; ++i)
        text << std::hex << std::setw(2) << std::setfill('0') << unsigned(digest[i]);
    return text.str();
}

static std::string sha256_bytes(const void* ptr, size_t bytes) {
    unsigned char digest[SHA256_DIGEST_LENGTH];
    SHA256(static_cast<const unsigned char*>(ptr), bytes, digest);
    return hex_digest(digest);
}

static std::string checked_digest(const DeviceBuffer& output, const char* reference, size_t bytes) {
    SHA256_CTX hash;
    SHA256_Init(&hash);
    constexpr size_t chunk = 4 * 1024 * 1024;
    std::vector<char> host(std::min(bytes, chunk));
    for (size_t offset = 0; offset < bytes; offset += chunk) {
        size_t length = std::min(bytes - offset, chunk);
        cuda_check(cudaMemcpy(host.data(), static_cast<const char*>(output.get()) + offset,
                              length, cudaMemcpyDeviceToHost));
        if (std::memcmp(host.data(), reference + offset, length))
            throw std::runtime_error("GPU output differs from original bytes");
        SHA256_Update(&hash, host.data(), length);
    }
    unsigned char digest[SHA256_DIGEST_LENGTH];
    SHA256_Final(digest, &hash);
    return hex_digest(digest);
}

template <typename Work>
static void warmup(cudaStream_t stream, Work work) {
    auto started = Clock::now();
    do {
        work();
        cuda_check(cudaStreamSynchronize(stream));
    } while (Clock::now() - started < std::chrono::milliseconds(1000));
}

template <typename Work>
static double timed(cudaStream_t stream, Work work) {
    auto started = Clock::now();
    work();
    cuda_check(cudaStreamSynchronize(stream));
    auto ms = std::chrono::duration<double, std::milli>(Clock::now() - started).count();
    if (!std::isfinite(ms) || ms <= 0) throw std::runtime_error("invalid wall time");
    return ms;
}

template <typename Work, typename Judge>
static std::vector<double> measure_full(cudaStream_t stream, Work work, Judge judge) {
    std::vector<double> samples;
    for (int repeat = 0; repeat < 10; ++repeat) {
        // Independent byte checks can leave the GPU idle. Rewarm before each sample.
        warmup(stream, work);
        samples.push_back(timed(stream, work));
        judge();
    }
    return samples;
}

static void write_array(const std::vector<double>& values) {
    std::cout << '[';
    for (size_t i = 0; i < values.size(); ++i)
        std::cout << (i ? "," : "") << values[i];
    std::cout << ']';
}

static void trunk_row(const std::string& path, size_t raw, size_t archive, size_t temp,
                      size_t windows, size_t read_bytes, const std::string& archive_sha,
                      const std::string& output_sha, const std::vector<double>& millis) {
    std::cout << "{\"path\":\"" << path << "\",\"raw_bytes\":" << raw
              << ",\"stored_bytes\":" << archive << ",\"temp_bytes\":" << temp
              << ",\"windows\":" << windows << ",\"read_bytes\":" << read_bytes
              << ",\"byte_equal\":true,\"archive_sha256\":\"" << archive_sha
              << "\",\"output_sha256\":\"" << output_sha << "\",\"samples_ms\":";
    write_array(millis);
    std::cout << "}\n" << std::flush;
}
