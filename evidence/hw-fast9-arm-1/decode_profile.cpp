#include "aceapex.h"
#include "misa77/misa77.h"

#include <algorithm>
#include <array>
#include <atomic>
#include <cerrno>
#include <chrono>
#include <csignal>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <linux/perf_event.h>
#include <stdexcept>
#include <sys/ioctl.h>
#include <sys/resource.h>
#include <sys/syscall.h>
#include <sys/time.h>
#include <ucontext.h>
#include <unistd.h>
#include <vector>

using Clock = std::chrono::steady_clock;
using Bytes = std::vector<std::uint8_t>;
using namespace std::chrono_literals;

static std::array<std::atomic<std::uintptr_t>, 1024> samples;
static std::atomic<std::size_t> next_sample;
static_assert(std::atomic<std::uintptr_t>::is_always_lock_free);
static_assert(std::atomic<std::size_t>::is_always_lock_free);

static void sample_cpu(int, siginfo_t*, void* context) {
    const auto index = next_sample.fetch_add(1, std::memory_order_relaxed);
    if (index < samples.size()) {
        auto* machine = static_cast<ucontext_t*>(context);
#if defined(__aarch64__)
        samples[index].store(machine->uc_mcontext.pc, std::memory_order_relaxed);
#elif defined(__x86_64__)
        samples[index].store(machine->uc_mcontext.gregs[REG_RIP], std::memory_order_relaxed);
#else
#error Unsupported program counter layout
#endif
    }
}

struct Counter {
    const char* name;
    int fd;
    int error;

    Counter(const char* label, unsigned id) : name(label) {
        perf_event_attr attributes{};
        attributes.type = PERF_TYPE_HARDWARE;
        attributes.size = sizeof(attributes);
        attributes.config = id;
        attributes.disabled = 1;
        attributes.exclude_kernel = 1;
        attributes.exclude_hv = 1;
        attributes.read_format = PERF_FORMAT_TOTAL_TIME_ENABLED | PERF_FORMAT_TOTAL_TIME_RUNNING;
        fd = static_cast<int>(syscall(SYS_perf_event_open, &attributes, 0, -1, -1, 0));
        error = fd < 0 ? errno : 0;
    }

    ~Counter() { if (fd >= 0) close(fd); }
    Counter(const Counter&) = delete;
    Counter& operator=(const Counter&) = delete;

    void enable() {
        if (fd >= 0 && (ioctl(fd, PERF_EVENT_IOC_RESET, 0) != 0 || ioctl(fd, PERF_EVENT_IOC_ENABLE, 0) != 0)) {
            error = errno;
            close(fd);
            fd = -1;
        }
    }

    void disable() const {
        if (fd >= 0) ioctl(fd, PERF_EVENT_IOC_DISABLE, 0);
    }

    void report(const char* codec) const {
        std::uint64_t value[3]{};
        if (fd >= 0 && read(fd, value, sizeof(value)) == static_cast<ssize_t>(sizeof(value)) && value[2] > 0) {
            std::cout << "counter\t" << codec << '\t' << name << '\t' << value[0] << '\t'
                      << value[1] << '\t' << value[2] << '\n';
        } else {
            std::cout << "counter-unavailable\t" << codec << '\t' << name << '\t' << error << '\n';
        }
    }
};

template<class Decode>
static void profile(const char* name, const Bytes& raw, Decode decode) {
    const auto warm_end = Clock::now() + 250ms;
    do { decode(); } while (Clock::now() < warm_end);

    Counter counters[] = {{"cycles", PERF_COUNT_HW_CPU_CYCLES},
                          {"instructions", PERF_COUNT_HW_INSTRUCTIONS},
                          {"branches", PERF_COUNT_HW_BRANCH_INSTRUCTIONS},
                          {"branch-misses", PERF_COUNT_HW_BRANCH_MISSES},
                          {"cache-misses", PERF_COUNT_HW_CACHE_MISSES}};
    next_sample.store(0, std::memory_order_relaxed);
    itimerval timer{};
    timer.it_interval.tv_usec = 10000;
    timer.it_value = timer.it_interval;
    rusage before{}, after{};
    getrusage(RUSAGE_THREAD, &before);
    for (auto& counter : counters) counter.enable();
    if (setitimer(ITIMER_PROF, &timer, nullptr) != 0) throw std::runtime_error("cannot start sampling");
    const auto start = Clock::now();
    unsigned repeats = 0;
    do { decode(); ++repeats; } while (Clock::now() < start + 3s);
    const auto elapsed = std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now() - start).count();
    timer = {};
    if (setitimer(ITIMER_PROF, &timer, nullptr) != 0) throw std::runtime_error("cannot stop sampling");
    for (const auto& counter : counters) counter.disable();
    getrusage(RUSAGE_THREAD, &after);

    std::cout << "decode\t" << name << '\t' << raw.size() << '\t' << repeats << '\t' << elapsed
              << '\t' << after.ru_minflt - before.ru_minflt << '\t' << after.ru_majflt - before.ru_majflt << '\n';
    for (const auto& counter : counters) counter.report(name);
    for (std::size_t i = 0; i < std::min(samples.size(), next_sample.load(std::memory_order_relaxed)); ++i) {
        std::cout << "pc\t" << name << '\t' << std::hex << samples[i].load(std::memory_order_relaxed)
                  << std::dec << '\n';
    }
}

int main(int argc, char** argv) try {
    if (argc != 2) throw std::runtime_error("expected the pinned input path");
    std::ifstream input(argv[1], std::ios::binary | std::ios::ate);
    const auto size = input.tellg();
    if (size != 211947520) throw std::runtime_error("unexpected Silesia size");
    Bytes raw(static_cast<std::size_t>(size)), restored(raw.size());
    input.seekg(0);
    if (!input.read(reinterpret_cast<char*>(raw.data()), size)) throw std::runtime_error("short input");

    struct sigaction sampling{};
    sampling.sa_sigaction = sample_cpu;
    sampling.sa_flags = SA_SIGINFO | SA_RESTART;
    sigemptyset(&sampling.sa_mask);
    if (sigaction(SIGPROF, &sampling, nullptr) != 0) throw std::runtime_error("cannot register sampler");

    Bytes ace(aceapex_compress_bound(raw.size()));
    const auto ace_size = aceapex_compress(raw.data(), raw.size(), ace.data(), ace.size(), 9, 1);
    if (ace_size != 90023179 || ace[8] != 3) throw std::runtime_error("profile archive differs from grid");
    auto decode_ace = [&] {
        if (aceapex_decompress_mt(ace.data(), ace_size, restored.data(), restored.size(), 1) != size) {
            throw std::runtime_error("ACEAPEX decode error");
        }
    };
    profile("aceapex 9", raw, decode_ace);
    if (restored != raw) throw std::runtime_error("ACEAPEX round trip differs");

    const auto config = misa77::config(3);
    Bytes misa(misa77::compress_bound(raw.size(), config));
    const auto misa_size = misa77::compress(raw.data(), raw.size(), misa.data(), misa.size(), config);
    if (misa_size != 90280397) throw std::runtime_error("misa77 profile archive differs from grid");
    auto decode_misa = [&] {
        if (misa77::decompress(misa.data(), misa_size, restored.data(), restored.size()) != raw.size()) {
            throw std::runtime_error("misa77 decode error");
        }
    };
    profile("misa77 3", raw, decode_misa);
    if (restored != raw) throw std::runtime_error("misa77 round trip differs");
    return 0;
} catch (const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 1;
}
