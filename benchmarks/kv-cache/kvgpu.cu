// kvgpu.cu - KVCACHE-2/2A: frame-wise entropy coding of a KV cache on the GPU, batched through the C APIs (no Python loop).
// Frames: F bytes (256 tokens x one layer x K or V). mode bf16split: each frame -> [high bytes][low bytes] (two F/2 elements);
// bf16plain / fp8: one element per frame. Rows: order-0 bound, DietGPU ANS (the entropy layer of aceapex's GPU path), nvCOMP
// ANS and Zstd (batched); with ACE=1 also aceapex open profile (level 12) one archive per frame, all decoded back to back on one
// stream, and a one-frame range read from a whole-file open archive. Ratio counts +40 B per frame (LMCache index, #4498).
// usage: kvgpu <file> <F> <mode> [ace]
#include "dietgpu/ans/GpuANSCodec.h"
#include "dietgpu/utils/StackDeviceMemory.h"
#include <nvcomp/ans.h>
#include <nvcomp/zstd.h>
#ifdef KV_ACE
#include "aceapex.h"
#include "aceapex_gpu.h"
#endif
#include <cuda_runtime.h>
#include <algorithm>
#include <cmath>
#include <charconv>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <string_view>
#include <string>
#include <vector>
using namespace dietgpu;
static bool parse_size(std::string_view input, size_t& size) {
    const auto parsed = std::from_chars(input.data(), input.data() + input.size(), size);
    return parsed.ec == std::errc{} && parsed.ptr == input.data() + input.size() && size > 0;
}
static std::vector<uint8_t> rd(const char* f) { std::vector<uint8_t> v; FILE* p = fopen(f, "rb"); if (!p) return v; fseek(p, 0, SEEK_END);
    long n = ftell(p);
    if (n > 0 && fseek(p, 0, SEEK_SET) == 0) {
        v.resize(static_cast<size_t>(n));
        if (fread(v.data(), 1, v.size(), p) != v.size()) v.clear();
    }
    fclose(p);
    return v;
}
#define CK(x) do { cudaError_t e_ = (x); if (e_ != cudaSuccess) { printf("CUDA %s at %d\n", cudaGetErrorString(e_), __LINE__); exit(1); } } while (0)
#define NK(x) do { nvcompStatus_t s_ = (x); if (s_ != nvcompSuccess) { printf("NVCOMP %d at %d\n", (int)s_, __LINE__); exit(1); } } while (0)
struct Tm {
    cudaEvent_t a, b;
    Tm() { CK(cudaEventCreate(&a)); CK(cudaEventCreate(&b)); }
    ~Tm() { cudaEventDestroy(a); cudaEventDestroy(b); }
    void go() { CK(cudaEventRecord(a)); }
    float stop() {
        CK(cudaEventRecord(b));
        CK(cudaEventSynchronize(b));
        float milliseconds;
        CK(cudaEventElapsedTime(&milliseconds, a, b));
        return milliseconds;
    }
};
static double med(std::vector<float> v) { std::sort(v.begin(), v.end()); return v[v.size() / 2]; }
int main(int argc, char** argv) {
    size_t F = 0;
    if (argc < 4 || argc > 5 || !parse_size(argv[2], F)) {
        fprintf(stderr, "Usage: kvgpu INPUT FRAME_BYTES bf16split|bf16plain|fp8 [ace]\n");
        return 2;
    }
    const std::string mode = argv[3];
    const bool split = mode == "bf16split";
    const bool run_ace = argc == 5 && std::string_view(argv[4]) == "ace";
    if ((!split && mode != "bf16plain" && mode != "fp8") || (mode != "fp8" && F % 2)
        || (argc == 5 && (!run_ace || !split))) {
        fprintf(stderr, "Invalid layout, frame size or ACEAPEX selection\n");
        return 2;
    }
#ifndef KV_ACE
    if (run_ace) {
        fprintf(stderr, "ACEAPEX support was omitted when compiling this binary\n");
        return 2;
    }
#endif
    const auto raw = rd(argv[1]);
    const size_t n = raw.size(), frames = n / F;
    if (!frames || n % F) {
        fprintf(stderr, "Input must contain at least one complete frame\n");
        return 2;
    }
    const size_t el = split ? F / 2 : F, nel = n / el;
    if (el > UINT32_MAX || nel > UINT32_MAX) {
        fprintf(stderr, "Batch geometry exceeds the 32-bit DietGPU interface\n");
        return 2;
    }
    std::vector<uint8_t> E(n);                                   // the element layout the coders see
    for (size_t f = 0; f < frames; f++) { const uint8_t* s = raw.data() + f * F; uint8_t* d = E.data() + f * F;
        if (split) for (size_t i = 0; i < F / 2; i++) { d[i] = s[2 * i + 1]; d[F / 2 + i] = s[2 * i]; } else memcpy(d, s, F); }
    double bits = 0; for (size_t e = 0; e < nel; e++) { size_t h[256] = {0}; const uint8_t* p = E.data() + e * el; for (size_t i = 0; i < el; i++) h[p[i]]++;
        for (int c = 0; c < 256; c++) if (h[c]) bits -= h[c] * std::log2((double)h[c] / el); }
    const double idx = 40.0 * frames; auto ratio = [&](double comp) { return n / (comp + idx); };
    printf("IN %s n %zu frames %zu F %zu mode %s elements %zu x %zu\n",
           std::filesystem::path(argv[1]).filename().string().c_str(), n, frames, F, mode.c_str(), nel, el);
    printf("ROW order0-bound ratio %.4f\n", ratio(bits / 8));
    uint8_t* dE; CK(cudaMalloc(&dE, n)); CK(cudaMemcpy(dE, E.data(), n, cudaMemcpyHostToDevice));
    uint8_t* dO; CK(cudaMalloc(&dO, n)); std::vector<uint8_t> back(n); const int R = 7;
    cudaStream_t st = 0;
    // ---- DietGPU ANS (batch pointer API, probability bits 10)
    {   auto res = makeStackMemory((size_t)6 << 30);
        std::vector<const void*> ip(nel); std::vector<uint32_t> sz(nel, (uint32_t)el); std::vector<void*> op(nel), dp(nel);
        const uint32_t mc = getMaxCompressedSize((uint32_t)el); uint8_t* dC; CK(cudaMalloc(&dC, (size_t)nel * mc));
        for (size_t i = 0; i < nel; i++) { ip[i] = dE + i * el; op[i] = dC + i * mc; dp[i] = dO + i * el; }
        auto csz = res.alloc<uint32_t>(st, nel); auto ok = res.alloc<uint8_t>(st, nel); auto osz = res.alloc<uint32_t>(st, nel);
        std::vector<float> te, td; Tm t;
        for (int r = 0; r < R; r++) { t.go(); ansEncodeBatchPointer(res, ANSCodecConfig(10, true), (uint32_t)nel, ip.data(), sz.data(), nullptr, op.data(), csz.data(), st); te.push_back(t.stop()); }
        auto cs = csz.copyToHost(st); double tot = 0; for (auto v : cs) tot += v;
        for (int r = 0; r < R; r++) { t.go(); ansDecodeBatchPointer(res, ANSCodecConfig(10, true), (uint32_t)nel, (const void**)op.data(), dp.data(), sz.data(), ok.data(), osz.data(), st); td.push_back(t.stop()); }
        CK(cudaMemcpy(back.data(), dO, n, cudaMemcpyDeviceToHost));
        printf("ROW dietgpu-ANS ratio %.4f enc_GBs %.2f %.2f dec_GBs %.2f %.2f exact %d\n", ratio(tot), n / med(te) / 1e6, n / *std::min_element(te.begin(), te.end()) / 1e6,
               n / med(td) / 1e6, n / *std::min_element(td.begin(), td.end()) / 1e6, (int)(back == E));
        if (back != E) return 1;
        CK(cudaFree(dC)); CK(cudaMemset(dO, 0, n)); }
    // ---- nvCOMP batched ANS and Zstd
    for (int alg = 0; alg < 2; alg++) {
        std::vector<void*> hip(nel), hop(nel), hdp(nel); std::vector<size_t> hsz(nel, el);
        size_t maxo = 0, tmpc = 0, tmpd = 0;
        if (alg == 0) { NK(nvcompBatchedANSCompressGetMaxOutputChunkSize(el, nvcompBatchedANSCompressDefaultOpts, &maxo));
                        NK(nvcompBatchedANSCompressGetTempSize(nel, el, nvcompBatchedANSCompressDefaultOpts, &tmpc, n, st));
                        NK(nvcompBatchedANSDecompressGetTempSize(nel, el, nvcompBatchedANSDecompressDefaultOpts, &tmpd, n, st)); }
        else          { NK(nvcompBatchedZstdCompressGetMaxOutputChunkSize(el, nvcompBatchedZstdCompressDefaultOpts, &maxo));
                        NK(nvcompBatchedZstdCompressGetTempSize(nel, el, nvcompBatchedZstdCompressDefaultOpts, &tmpc, n, st));
                        NK(nvcompBatchedZstdDecompressGetTempSize(nel, el, nvcompBatchedZstdDecompressDefaultOpts, &tmpd, n, st)); }
        maxo = (maxo + 15) & ~(size_t)15; uint8_t *dC, *tc, *td; CK(cudaMalloc(&dC, nel * maxo)); CK(cudaMalloc(&tc, tmpc + 1)); CK(cudaMalloc(&td, tmpd + 1));
        for (size_t i = 0; i < nel; i++) { hip[i] = dE + i * el; hop[i] = dC + i * maxo; hdp[i] = dO + i * el; }
        void **dip, **dop, **ddp; size_t *dsz, *dcs, *dbuf, *dact; nvcompStatus_t* dstat;
        CK(cudaMalloc(&dip, nel * 8)); CK(cudaMalloc(&dop, nel * 8)); CK(cudaMalloc(&ddp, nel * 8)); CK(cudaMalloc(&dsz, nel * 8)); CK(cudaMalloc(&dcs, nel * 8));
        CK(cudaMalloc(&dbuf, nel * 8)); CK(cudaMalloc(&dact, nel * 8)); CK(cudaMalloc(&dstat, nel * sizeof(nvcompStatus_t)));
        CK(cudaMemcpy(dip, hip.data(), nel * 8, cudaMemcpyHostToDevice)); CK(cudaMemcpy(dop, hop.data(), nel * 8, cudaMemcpyHostToDevice));
        CK(cudaMemcpy(ddp, hdp.data(), nel * 8, cudaMemcpyHostToDevice)); CK(cudaMemcpy(dsz, hsz.data(), nel * 8, cudaMemcpyHostToDevice));
        CK(cudaMemcpy(dbuf, hsz.data(), nel * 8, cudaMemcpyHostToDevice));
        std::vector<float> te, tdv; Tm t;
        for (int r = 0; r < R; r++) { t.go();
            if (alg == 0) NK(nvcompBatchedANSCompressAsync((const void* const*)dip, dsz, el, nel, tc, tmpc, dop, dcs, nvcompBatchedANSCompressDefaultOpts, dstat, st));
            else NK(nvcompBatchedZstdCompressAsync((const void* const*)dip, dsz, el, nel, tc, tmpc, dop, dcs, nvcompBatchedZstdCompressDefaultOpts, dstat, st));
            te.push_back(t.stop()); }
        std::vector<size_t> cs(nel); CK(cudaMemcpy(cs.data(), dcs, nel * 8, cudaMemcpyDeviceToHost)); double tot = 0; for (auto v : cs) tot += v;
        for (int r = 0; r < R; r++) { t.go();
            if (alg == 0) NK(nvcompBatchedANSDecompressAsync((const void* const*)dop, dcs, dbuf, dact, nel, td, tmpd, ddp, nvcompBatchedANSDecompressDefaultOpts, dstat, st));
            else NK(nvcompBatchedZstdDecompressAsync((const void* const*)dop, dcs, dbuf, dact, nel, td, tmpd, ddp, nvcompBatchedZstdDecompressDefaultOpts, dstat, st));
            tdv.push_back(t.stop()); }
        CK(cudaMemcpy(back.data(), dO, n, cudaMemcpyDeviceToHost));
        printf("ROW nvcomp-%s ratio %.4f enc_GBs %.2f %.2f dec_GBs %.2f %.2f exact %d\n", alg ? "Zstd" : "ANS", ratio(tot), n / med(te) / 1e6,
               n / *std::min_element(te.begin(), te.end()) / 1e6, n / med(tdv) / 1e6, n / *std::min_element(tdv.begin(), tdv.end()) / 1e6, (int)(back == E));
        if (back != E) return 1;
        CK(cudaFree(dC)); CK(cudaFree(tc)); CK(cudaFree(td));
        CK(cudaFree(dip)); CK(cudaFree(dop)); CK(cudaFree(ddp));
        CK(cudaFree(dsz)); CK(cudaFree(dcs)); CK(cudaFree(dbuf));
        CK(cudaFree(dact)); CK(cudaFree(dstat)); CK(cudaMemset(dO, 0, n)); }
#ifdef KV_ACE
    if (run_ace) {   // One archive per frame, with both planes in the same archive.
        setenv("AX_PROFILE", "open", 1);
        std::vector<std::vector<uint8_t>> arc(frames); double tot = 0; std::vector<size_t> off(frames + 1, 0);
        for (size_t f = 0; f < frames; f++) { std::vector<uint8_t> o(aceapex_compress_bound(F)); int64_t r = aceapex_compress(E.data() + f * F, F, o.data(), o.size(), 12, 1);
            if (r <= 0) { printf("ACE compress %lld\n", (long long)r); return 1; } o.resize(r); arc[f] = o; tot += r; off[f + 1] = off[f] + ((r + 255) & ~255ll); }
        uint8_t* dA; CK(cudaMalloc(&dA, off[frames])); std::vector<aceapex_gpu_plan*> pl(frames); size_t tmax = 256;
        for (size_t f = 0; f < frames; f++) { CK(cudaMemcpy(dA + off[f], arc[f].data(), arc[f].size(), cudaMemcpyHostToDevice));
            pl[f] = aceapex_gpu_plan_create(arc[f].data(), arc[f].size(), 0); if (!pl[f]) { printf("ACE plan %d\n", aceapex_gpu_last_error()); return 1; }
            tmax = std::max(tmax, aceapex_gpu_temp_bytes(pl[f])); }
        uint8_t* dT; CK(cudaMalloc(&dT, tmax)); int* dS; CK(cudaMalloc(&dS, 4)); CK(cudaMemset(dS, 0, 4));
        std::vector<float> tdv; Tm t;
        for (int r = 0; r < R; r++) {
            t.go();
            for (size_t f = 0; f < frames; f++) {
                if (aceapex_gpu_decompress_async(pl[f], dA + off[f], dO + f * F, dT, dS, 0, st)) {
                    fprintf(stderr, "ACEAPEX frame decode launch failed\n");
                    return 1;
                }
            }
            tdv.push_back(t.stop());
        }
        int s = 0; CK(cudaMemcpy(&s, dS, 4, cudaMemcpyDeviceToHost)); CK(cudaMemcpy(back.data(), dO, n, cudaMemcpyDeviceToHost));
        printf("ROW aceapex-open12-frames ratio %.4f dec_GBs %.2f %.2f exact %d status %d (one archive per frame, %zu launches back to back on one stream)\n", ratio(tot),
               n / med(tdv) / 1e6, n / *std::min_element(tdv.begin(), tdv.end()) / 1e6, (int)(back == E && !s), s, frames);
        if (back != E || s) return 1;
        for (auto* plan : pl) aceapex_gpu_plan_destroy(plan);
        CK(cudaFree(dA)); CK(cudaFree(dT));
        // whole-file open archive (1 MiB blocks): ratio and a one-frame range read
        std::vector<uint8_t> W(aceapex_compress_bound(n));
        const int64_t wr = aceapex_compress(E.data(), n, W.data(), W.size(), 12, 12);
        if (wr <= 0) {
            fprintf(stderr, "ACEAPEX whole-archive compression failed\n");
            return 1;
        }
        W.resize(wr);
        aceapex_gpu_plan* pw = aceapex_gpu_plan_create(W.data(), W.size(), 0);
        if (!pw) {
            fprintf(stderr, "ACEAPEX whole-archive plan failed: %d\n", aceapex_gpu_last_error());
            return 1;
        }
        uint8_t* dW; CK(cudaMalloc(&dW, W.size())); CK(cudaMemcpy(dW, W.data(), W.size(), cudaMemcpyHostToDevice));
        size_t rt = aceapex_gpu_range_temp_bytes(pw, F); uint8_t* dRT; CK(cudaMalloc(&dRT, std::max(rt, aceapex_gpu_temp_bytes(pw)))); uint8_t* dR; CK(cudaMalloc(&dR, F));
        std::vector<float> tr; bool rok = true; std::vector<uint8_t> fr(F);
        for (int r = 0; r < 64; r++) { const size_t f = (size_t)(r * 7919) % frames; t.go();
            if (aceapex_gpu_decompress_range_async(pw, dW, f * F, F, dR, dRT, dS, st)) {
                fprintf(stderr, "ACEAPEX range decode launch failed\n");
                return 1;
            }
            tr.push_back(t.stop());
            CK(cudaMemcpy(fr.data(), dR, F, cudaMemcpyDeviceToHost)); rok = rok && !memcmp(fr.data(), E.data() + f * F, F); }
        CK(cudaMemcpy(&s, dS, sizeof(s), cudaMemcpyDeviceToHost));
        rok = rok && !s;
        CK(cudaMemset(dO, 0, n));
        std::vector<float> tw;
        for (int r = 0; r < R; r++) {
            t.go();
            if (aceapex_gpu_decompress_async(pw, dW, dO, dRT, dS, 0, st)) {
                fprintf(stderr, "ACEAPEX whole-archive decode launch failed\n");
                return 1;
            }
            tw.push_back(t.stop());
        }
        CK(cudaMemcpy(&s, dS, sizeof(s), cudaMemcpyDeviceToHost));
        CK(cudaMemcpy(back.data(), dO, n, cudaMemcpyDeviceToHost));
        printf("ROW aceapex-open12-wholefile ratio %.4f (no per-frame index) dec_GBs %.2f; one-frame range read: median %.1f us, exact %d\n",
               (double)n / wr, n / med(tw) / 1e6, med(tr) * 1000.0, (int)rok);
        if (!rok || s || back != E) return 1;
        aceapex_gpu_plan_destroy(pw);
        CK(cudaFree(dW)); CK(cudaFree(dRT)); CK(cudaFree(dR)); CK(cudaFree(dS));
    }
#endif
    CK(cudaFree(dE)); CK(cudaFree(dO));
    return 0;
}
