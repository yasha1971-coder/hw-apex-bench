# Genomic storage, CPU and NVIDIA H100 · HW-TRUNK-GPU-1

One SHA-256-identified ACEAPEX v2 archive per corpus was tested on both machines. Full decode is in milliseconds. Section p50 / p99 is in microseconds. Stored bytes include the required indexes. `A/A FAIL` or `LOADED` withholds the affected timing and `N/S` marks an unavailable path in this test.

| Corpus | Codec | Stored B | Stored % | CPU full t1 ms | CPU full t16 ms | H100 full VRAM ms | H100 H2D + decode ms | CPU 4 KiB µs | CPU 64 KiB µs | H100 4 KiB µs | H100 64 KiB µs |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- |
| chr1.fa | ACEAPEX v2 / 12 | 59,414,445 | 23.397 | 100.635 | 24.798 | 12.813 | 14.356 | 431.212 / 642.432 | 439.460 / 879.871 | 7306.855 / 8985.102 | 7312.502 / 9017.418 |
| chr1.fa | BGZF / 3 | 80,538,274 | 31.716 | 503.329 | 51.469 | N/S | N/S | 132.203 / 265.804 | 264.514 / 274.089 | N/S | N/S |
| chr1.fa | Zstd-seekable / 3 | 80,693,943 | 31.777 | 201.049 | 27.683 | N/S | N/S | 50.590 / 101.636 | 102.873 / 110.216 | N/S | N/S |
| chr1.fa | nvCOMP Zstd | 80,119,664 | 31.551 | N/S | N/S | 7.450 | 9.569 | N/S | N/S | N/S | N/S |
| chr1.fa | nvCOMP LZ4 | 165,324,800 | 65.105 | N/S | N/S | 4.950 | 9.304 | N/S | N/S | N/S | N/S |
| chr1.fa | nvCOMP ANS | 91,112,704 | 35.880 | N/S | N/S | 0.277 | 2.686 | N/S | N/S | N/S | N/S |
| clean.fastq | ACEAPEX v2 / 12 | 334,919,494 | 25.012 | 771.279 | 189.853 | 56.677 | 65.478 | 1716.956 / 2639.564 | 1732.309 / 2829.059 | 52351.181 / 54626.950 | 52402.351 / 54632.925 |
| clean.fastq | BGZF / 3 | 367,468,147 | 27.443 | 2548.798 | 254.525 | N/S | N/S | 120.561 / 246.122 | 242.976 / 267.141 | N/S | N/S |
| clean.fastq | Zstd-seekable / 3 | 347,914,306 | 25.982 | 792.675 | 96.421 | N/S | N/S | 33.651 / 68.493 | 69.561 / 77.831 | N/S | N/S |
| clean.fastq | nvCOMP Zstd | 360,021,984 | 26.887 | N/S | N/S | 14.831 | 24.327 | N/S | N/S | N/S | N/S |
| clean.fastq | nvCOMP LZ4 | 614,099,552 | 45.861 | N/S | N/S | 12.174 | 28.383 | N/S | N/S | N/S | N/S |
| clean.fastq | nvCOMP ANS | 742,753,520 | 55.469 | N/S | N/S | 1.493 | 21.084 | N/S | N/S | N/S | N/S |

## Passport and verification

ACEAPEX 2.9.2 `e2cb0463c30d6d3dcce7321cc0ac80f779a09b30`, default v2 level 12, one encoder thread. CPU uses RAM archives on ace-core (AMD EPYC 4344P, Linux 5.15.0-163-generic, schedutil governor) and a 16-logical-CPU affinity for t16. GPU uses NVIDIA H100 80GB HBM3, driver 595.112.07, stock library and nvCOMP 5.3.0.16 with the pinned build. Full GPU rows use prebuilt plans and resident input or pinned host-to-device copy plus decode. Section readers reuse their initialized handles and use the same 1,000 offsets per read length, including both endpoints.
BGZF uses level 3 and the .gzi index. Zstd-seekable uses level 3, 64 KiB checksummed independent frames, and an external frame dispatcher for t16. nvCOMP batch entries include a benchmark container with padding and its index. Timing does not include SHA-256 verification. Each full decode and section has a recorded output digest. CPU/GPU timings have distinct hardware passports.
ACEAPEX uses its checked CPU full-decode entry point with XXH3 in the timed calls. GPU full decode uses flags=0 in timed calls, with plan validation and a separate XXH3 check. The initial CPU harness is pinned at `035e2626ddcb07bbb90d6f6efe277ffef31acd16`; the selective retry adds the cell-selection option while preserving the native binary and archived inputs. Exact compiler flags and binary/source hashes are in the linked receipts.
CPU A/A uses the smaller arm median as denominator (2% t1/sections, 5% t16), with per-cell foreign CPU boundary checks and corpus-start lock admission. GPU A/A uses the mean of the two arm estimators (5%). CPU section p50/p99 is the median across batches, GPU section p50/p99 is pooled across both repeats. Raw timing samples and control fields are in the receipts.

| Corpus | Input B | Input SHA-256 | ACEAPEX archive SHA-256 (CPU = H100) |
| --- | ---: | --- | --- |
| chr1.fa | 253,935,557 | `04ee6db2e94ccc4daddc168453189d8c17a01454ba67ac0443a73a0401408ee0` | `857c0a122392563294881aed06a497bcec46970fe1dfaf141a8f8252743e6406` |
| clean.fastq | 1,339,040,170 | `4904f5398e602a1e7fb0f9490897f7dc2bbf36d4faf045e33dd8d0770284cf60` | `7f2016639479fef9d7d831dc600de49f70d6af920a1a3f4736cd0cae4a8d9d85` |

## Preregistered predictions

- chr1 ACEAPEX is smaller than nvCOMP Zstd and LZ4 (75%): HIT.
- chr1 GPU resident ACEAPEX decode is slower than nvCOMP Zstd and LZ4 (75%): HIT.
- CPU t16 exceeds t1 on both corpora (80%): HIT, measured 4.058x and 4.063x.
- chr1 ACEAPEX 4 KiB CPU p99 exceeds BGZF (65%): HIT, 642.432 vs 265.804 µs.

## Native GPU range boundary

The pinned library selects the covering blocks and their stream-job segments for each request. The shared GPU schedule fixes all descriptor templates before executing those selected segments. Its range scratch allocation consists of the full plan scratch and the range window. No phase-by-phase timing was taken, so the cost of each stage remains unresolved.
[Source: selection](https://github.com/yasha1971-coder/aceapex/blob/e2cb0463c30d6d3dcce7321cc0ac80f779a09b30/src/aceapex_gpu_plan.h#L405-L435) · [Source: fixups and selected execution](https://github.com/yasha1971-coder/aceapex/blob/e2cb0463c30d6d3dcce7321cc0ac80f779a09b30/src/aceapex_gpu_lib.cu#L204-L260)

- chr1.fa: 806,209,280 B whole-decode scratch, 808,306,688 B for a 4 KiB range.
- clean.fastq: 2,467,017,728 B whole-decode scratch, 2,469,115,136 B for a 4 KiB range.

The recorded worker returned status 2 after all decode rows, during its final GPU clock query. The final memory-clock reading is unavailable. The exact original receipt and SHA-256 were retained. All output hashes, both archive identities, per-row A/A tests and the provider teardown independently passed the receipt audit.

Four CPU cells in the initial series had an unrelated CPU process above 10% at a timing boundary. The preregistered selective retry retained the first clean A/A-passing measurement for each of those cells. All initial samples and retry samples are included; the other 20 CPU cells use the initial series.

RunPod controller upper compute estimate USD 0.72. Provider deletion confirmed.

The public receipts preserve all recorded timing samples, control decisions and byte digests. Machine-identifying paths, process identities and unrelated runtime logs are excluded. The original GPU receipt SHA-256 is recorded in the public evidence.

[CPU chr1 receipt](cpu-chr1.jsonl) · [CPU chr1 retry](cpu-chr1-retry1.jsonl) · [CPU FASTQ receipt](cpu-fastq.jsonl) · [CPU FASTQ retry](cpu-fastq-retry1.jsonl) · [GPU numeric receipt and lifecycle](gpu-public.json) · [Preregistration](CALIBRATION.md)
