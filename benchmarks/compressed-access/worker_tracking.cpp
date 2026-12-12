#include <algorithm>
#include <array>
#include <atomic>
#include <cerrno>
#include <cstdint>
#include <memory>
#include <new>
#include <pthread.h>
#include <thread>
#include <time.h>
#include <vector>

#ifdef __APPLE__
#include <mach/mach.h>
#endif

uint64_t thread_cpu_ns() {
#ifdef __APPLE__
    thread_basic_info_data_t info{};
    mach_msg_type_number_t count = THREAD_BASIC_INFO_COUNT;
    const auto result = thread_info(pthread_mach_thread_np(pthread_self()), THREAD_BASIC_INFO,
                                    reinterpret_cast<thread_info_t>(&info), &count);
    if (result != KERN_SUCCESS) return 0;
    const auto& u = info.user_time;
    const auto& s = info.system_time;
    return uint64_t(u.seconds + s.seconds) * 1000000000 + uint64_t(u.microseconds + s.microseconds) * 1000;
#else
    timespec stamp{};
    if (clock_gettime(CLOCK_THREAD_CPUTIME_ID, &stamp) != 0) return 0;
    return uint64_t(stamp.tv_sec) * 1000000000 + stamp.tv_nsec;
#endif
}

namespace {
std::array<uint64_t, 16> elapsed{};
std::atomic<size_t> spawned{0};

struct Job {
    void* (*worker)(void*);
    void* arg;
    size_t slot;
};

void* track_worker(void* context) {
    const std::unique_ptr<Job> job(static_cast<Job*>(context));
    const auto start = thread_cpu_ns();
    void* result = job->worker(job->arg);
    const auto stop = thread_cpu_ns();
    elapsed[job->slot] = stop >= start ? stop - start : 0;
    return result;
}

int tracked_pthread_create(pthread_t* thread, const pthread_attr_t* attr, void* (*worker)(void*), void* arg) {
    const size_t slot = spawned.fetch_add(1);
    if (slot >= elapsed.size()) return EAGAIN;
    auto* job = new (std::nothrow) Job{worker, arg, slot};
    if (!job) return EAGAIN;
    const int status = pthread_create(thread, attr, track_worker, job);
    if (status != 0) delete job;
    return status;
}
}

void reset_worker_cpu() {
    spawned.store(0);
    elapsed.fill(0);
}

std::vector<uint64_t> spawned_worker_cpu() {
    return {elapsed.begin(), elapsed.begin() + std::min(spawned.load(), elapsed.size())};
}

// This translation unit is used only for the audit. The throughput binary
// links the uninstrumented library.
#define pthread_create tracked_pthread_create
#include "aceapex_api.cpp"
#undef pthread_create
