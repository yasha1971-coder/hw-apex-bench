[written by ChatGPT (AI) at the author's request; checked by the author]

# KV-cache compression benchmark

This benchmark measures stored size, compression throughput, and decompression throughput for Qwen2.5-1.5B-Instruct KV tensors. The inputs are 4,096 enwik8 tokens and 16,384 tokens of C++ source. The BF16 inputs contain 117,440,512 B and 469,762,048 B, respectively. Their FP8 counterparts use E4M3FN with a scale per key or value tensor. [Input hashes](data.sha256) · [Pinned C++ prompt source](https://github.com/yasha1971-coder/aceapex/tree/81c68627b74cc93283bafff11aee49c635f5bb01/src)

## Method

- A frame covers 256 tokens from one layer's key or value tensor. Each input has 896 or 3,584 frames. The frame is 128 KiB for BF16 and 64 KiB for FP8. BF16 byte splitting places the high bytes first and the low bytes second. CPU codecs and ACEAPEX take both byte planes as one frame. The batched nvCOMP and DietGPU paths take each 64 KiB plane as a separate input item.
- Ratio is uncompressed bytes divided by compressed bytes plus 40 B of index overhead per frame. The whole-archive ACEAPEX row uses its own archive layout and native index. FP8 scales are stored separately from the measured FP8 payloads. The zero-order reference comes from the byte histogram of each GPU input item.
- CPU measurements used one thread on an AMD EPYC 4344P, Zstandard 1.6.0, and ACEAPEX 2.9.1. Decode throughput uses the median of five passes. GPU measurements used one NVIDIA L4 (sm_89), CUDA 13, nvCOMP 6.1.0.15 for CUDA 13, and DietGPU at `a4d70a1`. The GPU rates use the median of seven passes per run. The archived GPU records include two runs and show the median and maximum per run. [CPU logs](logs/cpu.out) · [CPU level sweep](logs/cpu2.out) · [GPU log](logs/gpu.log)
- Throughput uses uncompressed bytes and decimal MB/s or GB/s. GPU inputs and outputs stay in VRAM during timing. Byte splitting, plan construction, and host–device transfers are outside the timed region. The codecs compare decoded bytes with their prepared input. The whole-archive ACEAPEX `exact` field reports the result of 64 sampled single-frame range reads.

The method check reproduced the KVBytePack snapshot at `ccbd719` using its pinned public corpus. Byte splitting and Zstandard level 1 produced **5,471,264 B, or 1.4374×**, over 480 independent 16 KiB frames. This check sums compressed payload bytes. [KVBytePack snapshot](https://github.com/mynotwo/kvbytepack/blob/ccbd71958e230ba812f7a144d5df16749b3202d6/experiments/lmcache-gpu-decode-snapshot/README.md)

## CPU results, BF16 byte-split

The Zstandard rows use the enwik8 input. The ACEAPEX throughput range covers the recorded runs. The full logs retain per-run measurements.

| Codec | Ratio | Compression (MB/s) | Decompression (GB/s) |
|---|---:|---:|---:|
| Zstandard 1 | 1.321 | 557 | 1.69 |
| Zstandard 3 | 1.363 | 372 | 1.61 |
| Zstandard 5 | 1.400 | 212 | 2.28 |
| Zstandard 9 | 1.389 | 83 | 2.58 |
| Zstandard 12 | 1.389 | 41 | 2.51 |
| Zstandard 13 | 1.420 | 24.7 | 2.08 |
| Zstandard 14 / 15 | 1.428 | 19.8 | 2.19 |
| Zstandard 16–18 | 1.462 | 17 | 2.16 |
| Zstandard 19 | 1.472 | 8.9 | 1.82 |
| ACEAPEX 13 | 1.429 | 117–125 | 2.07–2.28 |

## GPU results, BF16 byte-split

Ratios below use enwik8. In the last row, the two whole-archive throughput values correspond to the 117 MB and 470 MB inputs, in that order. A dash marks a measurement outside this run.

| Codec and archive layout | Ratio | Compression (GB/s) | Decompression (GB/s) |
|---|---:|---:|---:|
| Zero-order reference | 1.486 | — | — |
| nvCOMP Zstandard, batch | 1.454 | 2.4 | 16–19 |
| nvCOMP ANS, batch | 1.420 | 93 | 120 |
| DietGPU ANS, batch | 1.409 | 42 | 65 |
| ACEAPEX 12 open, one archive per frame | 1.449 | — | 0.08 |
| ACEAPEX 12 open, whole archive with 1 MiB blocks | 1.345 | — | 5.3 / 17.0 |

The ACEAPEX per-frame run submitted the independent archive plans consecutively on one stream. Reading one frame from the whole archive took a median of 9.0 ms on the L4.

## GPU results, plain BF16 and FP8 E4M3FN

| Input layout | Codec | Ratio | Compression (GB/s) | Decompression (GB/s) |
|---|---|---:|---:|---:|
| Plain BF16 | Zero-order reference | 1.277 | — | — |
| Plain BF16 | nvCOMP Zstandard | 1.285 | 1.2 | 12 |
| Plain BF16 | nvCOMP ANS | 1.250 | 68 | 112 |
| Plain BF16 | DietGPU ANS | 1.222 | 41 | 58 |
| FP8 | Zero-order reference | 1.200 | — | — |
| FP8 | nvCOMP Zstandard | 1.204 | 1.3 | 9.5–12 |
| FP8 | nvCOMP ANS | 1.150 | 83–85 | 106–108 |
| FP8 | DietGPU ANS | 1.134 | 38 | 58 |

## Scope

The archived results cover one 1.5B model, one CPU, and one GPU model. FP8 was computed from the generated BF16 tensors in this harness. The benchmark covers the codec calls in memory. Application-level timings would also include storage, transfers, work scheduling, and consumption of the reconstructed KV tensors.

## Reproduce

Use Linux with an NVIDIA L4-class GPU or compatible hardware, the CUDA 13 toolkit, nvCOMP 6.1.0.15 for CUDA 13, a C++ toolchain, Git, CMake and curl. Set `NVCOMP_ROOT` to the nvCOMP installation directory. In a Python virtual environment, install NumPy, `zstandard==0.25.0`, PyTorch and Transformers. The original generation stack recorded PyTorch 2.14.1+cu130 and Transformers 5.24.1. The runner pins the source checkouts and the model for replay. The original run did not record the model revision. Regenerated tensors can differ across platforms, so the runner verifies the recorded SHA-256 values before timing.

From the repository root, supply the extracted enwik8 file and a scratch directory.

```bash
bash benchmarks/kv-cache/run.sh reproduce --enwik8 /path/to/enwik8 --work-dir /path/to/work
```

The independent method check uses a public NPZ. It requires only NumPy and `zstandard==0.25.0` in the Python environment.

```bash
bash benchmarks/kv-cache/run.sh method-check --work-dir /path/to/work
```

External dependencies include KVBytePack (Apache-2.0), DietGPU (MIT), and the nvCOMP C API. The repository contains the benchmark harness and measurements. [KVBytePack license](https://github.com/mynotwo/kvbytepack/blob/ccbd71958e230ba812f7a144d5df16749b3202d6/LICENSE) · [DietGPU license](https://github.com/facebookresearch/dietgpu/blob/a4d70a14066d2c3e5fe1849b3723e4cd423eee7e/LICENSE.md) · [nvCOMP C API](https://docs.nvidia.com/cuda/nvcomp/c_api.html)
