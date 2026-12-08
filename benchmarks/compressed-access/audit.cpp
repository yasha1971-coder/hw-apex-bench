#include "aceapex.h"

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstring>
#include <ctime>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>

#ifdef __APPLE__
#include <mach/mach.h>
#include <pthread.h>
#else
#include <filesystem>
#include <sys/syscall.h>
#include <unistd.h>
#endif

using Clock = std::chrono::steady_clock;
using namespace std::chrono_literals;

static double seconds(Clock::duration elapsed) {
    return std::chrono::duration<double>(elapsed).count();
}

static void require(bool ok, const char* error) {
    if (!ok) throw std::runtime_error(error);
}

static std::vector<uint64_t> active_cpu_ns() {
    std::vector<uint64_t> times;
#ifdef __APPLE__
    const thread_t self = pthread_mach_thread_np(pthread_self());
    thread_act_array_t threads;
    mach_msg_type_number_t count;
    if (task_threads(mach_task_self(), &threads, &count) != KERN_SUCCESS) return times;
    for (mach_msg_type_number_t i = 0; i < count; ++i) {
        thread_basic_info_data_t info{};
        mach_msg_type_number_t size = THREAD_BASIC_INFO_COUNT;
        if (threads[i] != self &&
            thread_info(threads[i], THREAD_BASIC_INFO, reinterpret_cast<thread_info_t>(&info), &size) == KERN_SUCCESS) {
            const auto& u = info.user_time;
            const auto& s = info.system_time;
            times.push_back(uint64_t(u.seconds + s.seconds) * 1000000000 + uint64_t(u.microseconds + s.microseconds) * 1000);
        }
        mach_port_deallocate(mach_task_self(), threads[i]);
    }
    vm_deallocate(mach_task_self(), reinterpret_cast<vm_address_t>(threads), count * sizeof(thread_t));
#else
    const auto self = std::to_string(syscall(SYS_gettid));
    std::error_code error;
    for (const auto& task : std::filesystem::directory_iterator("/proc/self/task", error)) {
        if (task.path().filename() == self) continue;
        std::ifstream stat(task.path() / "schedstat");
        uint64_t cpu;
        if (stat >> cpu) times.push_back(cpu);
    }
#endif
    std::sort(times.begin(), times.end());
    return times;
}

static void probe(const char* path, int workers) {
    std::ifstream in(path, std::ios::binary | std::ios::ate);
    require(bool(in), "open ACEAPEX archive for audit");
    std::vector<char> archive(static_cast<size_t>(in.tellg()));
    in.seekg(0);
    require(bool(in.read(archive.data(), archive.size())) && archive.size() >= 68, "read ACEAPEX archive");
    uint64_t original;
    std::memcpy(&original, archive.data() + 12, sizeof(original));
    std::vector<char> output(original);
    std::atomic<bool> done{false};
    std::atomic<uint64_t> generation{0};
    std::vector<uint64_t> snapshot;
    size_t samples = 0;
    std::thread observer([&] {
        while (!done.load(std::memory_order_relaxed)) {
            const auto phase = generation.load(std::memory_order_acquire);
            if (phase % 2 == 1) {
                auto sample = active_cpu_ns();
                // A directory walk can straddle successive decode pools. Keep only
                // observations collected within one invocation of the stock API.
                if (generation.load(std::memory_order_acquire) == phase) {
                    sample.erase(sample.begin(), std::upper_bound(sample.begin(), sample.end(), 0));
                    if (sample.size() > snapshot.size() || (sample.size() == snapshot.size() && snapshot < sample))
                        snapshot = std::move(sample);
                    ++samples;
                }
            }
            std::this_thread::sleep_for(100us);
        }
    });
    const auto begin = Clock::now();
    const auto cpu = std::clock();
    size_t loops = 0;
    int64_t decoded;
    do {
        generation.fetch_add(1, std::memory_order_acq_rel);
        decoded = aceapex_decompress_mt(archive.data(), archive.size(), output.data(), output.size(), workers);
        generation.fetch_add(1, std::memory_order_acq_rel);
        ++loops;
    } while (decoded == static_cast<int64_t>(output.size()) && Clock::now() - begin < 600ms);
    const auto end = Clock::now();
    const auto used = std::clock() - cpu;
    done.store(true, std::memory_order_relaxed);
    observer.join();
    require(decoded == static_cast<int64_t>(output.size()), "ACEAPEX audit decode");
    std::cout << "{\"samples\":" << samples << ",\"wall_ms\":" << seconds(end - begin) * 1000
              << ",\"process_cpu_ms\":" << 1000.0 * used / CLOCKS_PER_SEC
              << ",\"decode_mb_s\":" << original * loops / seconds(end - begin) / 1e6 << ",\"worker_cpu_ns\":[";
    for (size_t i = 0; i < snapshot.size(); ++i) std::cout << (i ? "," : "") << snapshot[i];
    std::cout << "]}\n";
}

static void memory_copy(int n) {
    constexpr size_t bytes = size_t{128} << 20;
    std::vector<char> source(bytes, 17), target(bytes, 0);
    std::vector<uint64_t> counts(n);
    std::vector<std::thread> pool;
    std::atomic<int> ready{0};
    std::atomic<bool> start{false};
    Clock::time_point stop;
    for (int i = 0; i < n; ++i) {
        pool.emplace_back([&, i] {
            const size_t span = bytes / n;
            const size_t pos = span * i;
            std::memcpy(target.data() + pos, source.data() + pos, span);
            ready.fetch_add(1);
            while (!start.load(std::memory_order_acquire)) std::this_thread::yield();
            do {
                std::memcpy(target.data() + pos, source.data() + pos, span);
                asm volatile("" ::: "memory");
                counts[i] += span;
            } while (Clock::now() < stop);
        });
    }
    while (ready.load() != n) std::this_thread::yield();
    const auto begin = Clock::now();
    stop = begin + 500ms;
    start.store(true, std::memory_order_release);
    for (auto& worker : pool) worker.join();
    const auto elapsed = Clock::now() - begin;
    require(target == source, "RAM-copy output differs");
    uint64_t copied = 0;
    for (uint64_t count : counts) copied += count;
    std::cout << copied / seconds(elapsed) / 1e6 << '\n';
}

int main(int argc, char** argv) {
    try {
        const std::string mode = argc > 1 ? argv[1] : "";
        require((mode == "ace" && argc == 4) || (mode == "copy" && argc == 3), "audit ace ARCHIVE N; audit copy N");
        const int threads = std::stoi(argv[argc - 1]);
        require(threads == 1 || threads == 2 || threads == 4, "invalid worker count");
        if (mode == "ace") probe(argv[2], threads);
        else memory_copy(threads);
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
