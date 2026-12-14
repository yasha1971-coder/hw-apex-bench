[written by ChatGPT (AI) at the author's request; checked by the author]

# ACEAPEX on one H100: CPU and GPU

Measured on 2026-12-14 UTC on one NVIDIA H100 SXM (80 GB) with an Intel Xeon Platinum 8468 host and a 17-CPU container quota. Window latency is for a batch of 10,000 reads of 16 KiB each. Throughput is input bytes per second in decimal GB/s. Each section uses the source and versions below.

Benchmark commit `9347b4fe33039823850fa5409ca5cf56ff70b9ce`. ACEAPEX commit `4c3b63778d0a68de013f44aca4b9327c3703b40a`.

G1 passed. CPU and GPU restored the same hg38 chr1 ACEAPEX open archive byte for byte. The GPU rejected the altered header.

The pinned source exposes GPU decode and windows. Production GPU encode and direct compressed search are unavailable.

```text
name, driver_version, clocks.max.sm [MHz], clocks.max.memory [MHz], memory.total [MiB], power.limit [W]
NVIDIA H100 80GB HBM3, 595.112.07, 1980 MHz, 2619 MHz, 81559 MiB, 700.00 W
aceapex_commit=4c3b63778d0a68de013f44aca4b9327c3703b40a
nvcomp_version=6.0.0.12
window_driver_commit=2f7cb75b95adad00af1aff27b3d42885312f4fbe
dietgpu_commit=a4d70a14066d2c3e5fe1849b3723e4cd423eee7e
g++ (Ubuntu 13.2.0-23ubuntu4) 13.2.0
nvcc: NVIDIA (R) Cuda compiler driver
Copyright (c) 2005-2024 NVIDIA Corporation
Built on Tue_Oct_29_23:50:19_PDT_2024
Cuda compilation tools, release 12.6, V12.6.85
Build cuda_12.6.r12.6/compiler.35059454_0
libhts-dev:amd64	1.19+ds-1.1build3
libzstd-dev:amd64	1.5.5+dfsg2-2ubuntu0.1
tabix	1.19+ds-1.1build3
```

Runpod $4.39/h; 1.801 controller hours; compute upper estimate $7.91. Pod deletion confirmed.

## Resident decode and pinned transfers · hg38 chr1

| Path | Stored B | Stored % | Scratch allocation B | D p50 GB/s | A/A |
|---|---:|---:|---:|---:|---:|
| aceapex-vram | 62,041,847 | 24.432% | 371,068,672 | 25.387 | 0.214% |
| aceapex-pinned-h2d-decode | 62,041,847 | 24.432% | 371,068,672 | 21.723 | 0.129% |
| raw-pinned-h2d | 253,935,557 | 100.000% | 0 | 42.456 | 0.024% |
| nvcomp-lz4-vram | 165,324,800 | 65.105% | 0 | 57.722 | 0.024% |
| nvcomp-gdeflate-vram | 112,508,208 | 44.306% | 0 | 89.281 | 0.074% |
| nvcomp-zstd-vram | 80,119,664 | 31.551% | 788,683,671 | 33.867 | 0.224% |
| nvcomp-ans-vram | 95,606,448 | 37.650% | 0 | 1,104.298 | 0.195% |
| dietgpu-ans-vram | 97,430,256 | 38.368% | 4,294,967,296 | 685.956 | 0.406% |

ACEAPEX and the CUDA comparators restored the original bytes. Scratch is the supplied allocation. The nvCOMP and DietGPU rows use 64 KiB chunks.

## 10,000 paired 16 KiB windows · hg38 chr1

| Path | Stored B incl. index | Batch p50 ms | Batch p99 ms | Windows/s | A/A |
|---|---:|---:|---:|---:|---:|
| ace | 62,041,847 | 10.656 | 11.063 | 938,470 | 0.433% |
| zstd | 80,748,242 | 5.300 | 5.355 | 1,886,807 | 0.042% |
| lz4 | 167,462,161 | 3.053 | 3.103 | 3,275,772 | 0.182% |

## CPU API throughput on the same pod · Silesia

| Level | Threads | Stored B | C GB/s | D GB/s | C A/A | D A/A |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1 | 130,490,328 | 0.692 | 6.371 | 0.671% | 0.422% |
| 1 | 2 | 130,490,328 | 0.642 | 8.273 | 1.350% | 0.295% |
| 1 | 4 | 130,490,328 | 1.136 | 16.054 | 0.803% | 1.959% |
| 1 | 8 | 130,490,328 | 1.817 | 29.123 | 0.150% | 0.720% |
| 1 | 16 | 130,490,328 | 2.531 | 45.381 | 0.962% | 1.457% |
| 9 | 1 | 90,023,179 | 0.001 | 5.615 | 0.587% | 0.158% |
| 9 | 2 | 90,023,179 | 0.001 | 4.202 | 0.076% | 0.536% |
| 9 | 4 | 90,023,179 | — | — | 5.403% | 16.551% |
| 9 | 8 | 90,023,179 | 0.004 | 14.253 | 0.731% | 0.694% |
| 9 | 16 | 90,023,179 | 0.007 | 24.089 | 0.105% | 2.432% |
| 13 | 1 | 67,051,282 | 0.144 | 0.947 | 0.904% | 0.786% |
| 13 | 2 | 67,051,282 | 0.171 | 0.999 | 0.555% | 0.088% |
| 13 | 4 | 67,051,282 | 0.298 | 1.964 | 0.360% | 0.107% |
| 13 | 8 | 67,051,282 | 0.452 | 2.621 | 1.203% | 1.725% |
| 13 | 16 | 67,051,282 | 0.488 | 3.827 | 0.266% | 0.741% |
| 22 | 1 | 49,764,935 | 0.004 | 0.065 | 0.040% | 0.003% |
| 22 | 2 | 49,764,935 | 0.006 | 0.098 | 0.240% | 1.590% |
| 22 | 4 | 49,764,935 | 0.011 | — | 3.671% | 8.385% |
| 22 | 8 | 49,764,935 | 0.020 | 0.305 | 1.874% | 2.242% |
| 22 | 16 | 49,764,935 | 0.033 | 0.502 | 2.149% | 1.525% |

## Container disk to ready bytes in VRAM

| Corpus | Path | Stored B | Read B p50 | p50 ms | p99 ms | A/A |
|---|---|---:|---:|---:|---:|---:|
| hprc-prefixes.fa | nvcomp-zstd-disk-h2d-decode | 123,607,712 | 123,609,088 | 48.599 | 76.619 | 3.127% |
| git-snapshots.tar-concat | raw-disk-h2d | 145,018,880 | 145,018,880 | 43.336 | 47.088 | 1.095% |
| git-snapshots.tar-concat | aceapex-disk-h2d-decode | 42,197,193 | 42,201,088 | 49.438 | 56.816 | 3.202% |
| git-snapshots.tar-concat | zstd-long31-cpu-disk-h2d | 11,253,547 | 11,255,808 | 74.049 | 77.552 | 4.437% |
| git-snapshots.tar-concat | nvcomp-zstd-disk-h2d-decode | 39,565,424 | 39,567,360 | 16.436 | 20.112 | 3.885% |
| nasa-http-jul95.log | raw-disk-h2d | 205,242,368 | 205,242,368 | 75.407 | 169.949 | 3.254% |
| nasa-http-jul95.log | aceapex-disk-h2d-decode | 22,040,375 | 22,040,576 | 30.559 | 33.293 | 2.611% |
| nasa-http-jul95.log | zstd-long31-cpu-disk-h2d | 20,865,195 | 20,869,120 | 162.783 | 168.529 | 4.619% |
| nasa-http-jul95.log | nvcomp-zstd-disk-h2d-decode | 26,626,672 | 26,628,096 | 12.532 | 14.338 | 3.466% |
| clean.fastq | zstd-long31-cpu-disk-h2d | 338,939,230 | 338,939,904 | 1407.225 | 1745.494 | 2.816% |
| clean.fastq | nvcomp-zstd-disk-h2d-decode | 360,021,984 | 360,022,016 | 136.881 | 145.374 | 2.404% |

HPRC comprises three prefixes of up to 128 MiB each. The Git corpus concatenates three source-tree snapshots. Disk read bytes are kernel accounting on the pod, including read-ahead.
The HPRC and FASTQ inputs were staged from the network volume to the same container disk used for timing.

## Withheld timings

- L9/t4: C A/A 5.403%, D A/A 16.551%.
- L22/t4: C A/A 3.671%, D A/A 8.385%.
- hprc-prefixes.fa / raw-disk-h2d: A/A 9.142%; cold read bytes 402,653,184 minimum.
- hprc-prefixes.fa / aceapex-disk-h2d-decode: A/A 6.226%; cold read bytes 99,758,080 minimum.
- hprc-prefixes.fa / zstd-long31-cpu-disk-h2d: A/A 12.528%; cold read bytes 118,312,960 minimum.
- clean.fastq / raw-disk-h2d: A/A 9.973%; cold read bytes 1,339,043,840 minimum.
- clean.fastq / aceapex-disk-h2d-decode: A/A 21.257%; cold read bytes 372,432,896 minimum.

## Preregistered predictions

| Axis | Prediction | Result | Verdict |
|---|---|---|---|
| G1 | Same open archive restored byte for byte | CPU and H100 restored all 253,935,557 B. The H100 rejected the altered header. | HIT |
| G2 | 60–220 GB/s, resident ACEAPEX | 25.387 GB/s | MISS |
| G3 | ACEAPEX at 0.35–0.90× nvCOMP zstd windows/s | 0.497× | HIT |
| G4 | ACEAPEX transfer and decode at 1.2–2.8× raw H2D | 0.512× | MISS |
| G5 | chr1 archive at most 30% of its input | 24.432% stored, 371,068,672 B scratch allocation | HIT |
| G6 | At least one of the three registered corpora reaches 1.15× raw disk-to-VRAM | NASA July logs 2.47×, Git snapshots 0.877×. Raw and ACEAPEX HPRC timings withheld. | HIT |
| G6 extra | FASTQ at least 1.15× raw disk-to-VRAM | Raw and ACEAPEX A/A exceeded 5%. | Unscored |
| CPU L1 C | t16/t1 at least 2.5× | 3.657× | HIT |
| CPU L1 D | t16/t1 within 1.1–4.0× | 7.123× | MISS above range |

On the NASA July logs, the ACEAPEX archive stored 22,040,375 of 205,242,368 B (9.31× compression). Qualified median end-to-end times were 75.407 ms raw, 30.559 ms ACEAPEX, 162.783 ms CPU zstd long and 12.532 ms nvCOMP zstd. The same run also measured all four paths on Git snapshots. GPU encode and direct compressed search have no measured rows in this source.

[Preregistration](CALIBRATION.md) · [Receipt SHA-256 and measurement file hashes](receipt.json) · [Run and raw receipt artifact](https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/49237619112)
