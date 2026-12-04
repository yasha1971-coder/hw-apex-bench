#pragma once

#include "baseline_archive.hpp"

#include <cstdint>
#include <limits>
#include <stdexcept>
#include <time.h>

namespace crown2phase {

struct Times {
    std::uint64_t entropy_ns = 0;
    std::uint64_t inverse_ns = 0;
    std::uint64_t entropy_calls = 0;
    std::uint64_t inverse_calls = 0;
    std::uint64_t bwt_domain_bytes = 0;
};

// The probe owns this sink for the candidate. The baseline DSO has its own
// private sink so phase instrumentation does not interpose either libsais.
extern thread_local Times* h24_active;

inline std::uint64_t clock_ns(clockid_t clock) {
    constexpr std::uint64_t ns_per_second = 1'000'000'000;
    timespec now{};
    if (::clock_gettime(clock, &now) != 0 || now.tv_sec < 0 || now.tv_nsec < 0 ||
        now.tv_nsec >= static_cast<long>(ns_per_second)) {
        throw std::runtime_error("invalid phase clock reading");
    }
    const auto seconds = static_cast<std::uint64_t>(now.tv_sec);
    const auto ns = static_cast<std::uint64_t>(now.tv_nsec);
    if (seconds > (std::numeric_limits<std::uint64_t>::max() - ns) / ns_per_second) {
        throw std::runtime_error("phase clock reading overflows nanoseconds");
    }
    return seconds * ns_per_second + ns;
}

inline std::uint64_t monotonic_ns() {
    return clock_ns(CLOCK_MONOTONIC_RAW);
}

inline std::uint64_t thread_ns() {
    return clock_ns(CLOCK_THREAD_CPUTIME_ID);
}

inline std::uint64_t elapsed_ns(std::uint64_t start) {
    const auto end = monotonic_ns();
    if (end < start) throw std::runtime_error("phase clock moved backward");
    return end - start;
}

} // namespace crown2phase

namespace crown2 {

[[nodiscard]] CROWN2_BASELINE_API bool baseline_archive_decode_phased(
    const std::vector<std::uint8_t>& packet, std::uint32_t n,
    std::vector<std::uint8_t>& output, std::string& error,
    crown2phase::Times& times);

} // namespace crown2
