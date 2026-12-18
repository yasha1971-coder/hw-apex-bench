# Compressed Access Benchmark

## Genomic storage, CPU and NVIDIA H100 · HW-TRUNK-GPU-1

**Default ACEAPEX v2 / 12 stored 23.40% of chr1 and 25.01% of FASTQ, including required indexes.** For each input, the same SHA-256-identified archive decoded byte-exactly on AMD EPYC and NVIDIA H100. [Results and verification][trunk-results]

[Region read, search, reproducibility and nightly history](DETAILS.md) · [Add your codec](DETAILS.md#add-your-codec)

Stored sizes include required indexes and container overhead. Full decode is in ms; region p50 / p99 is in µs. `N/S` marks an unavailable or unmeasured path in this test. Links marked P1 open the measured receipts. [Timing boundaries and hardware](DETAILS.md#hw-trunk-gpu-1-method).

The CPU-only `--ra` rows use the same v2 format with 64 KiB blocks at pinned upstream revision `e39a696` (version header 2.9.3). The default CPU/H100 snapshot is v2.9.2. The two versions differ in Zstd frame checksums and CPU XXH3, and the same-source default control measures bytes only. [RA passport, controls and raw receipts][ra-results].

| Corpus | Codec | Stored B | Stored % | CPU full t1 ms | CPU full t16 ms | H100 full VRAM ms | H100 H2D + decode ms | CPU 4 KiB µs | CPU 64 KiB µs | H100 4 KiB µs | H100 64 KiB µs |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- |
| chr1.fa | ACEAPEX v2 / 12 | [59,414,445 · P1][trunk-chr1] | [23.397 · P1][trunk-chr1] | [100.635 · P1][trunk-chr1-retry] | [24.798 · P1][trunk-chr1] | [12.813 · P1][trunk-h100] | [14.356 · P1][trunk-h100] | [431.212 / 642.432 · P1][trunk-chr1] | [439.460 / 879.871 · P1][trunk-chr1] | [7306.855 / 8985.102 · P1][trunk-h100] | [7312.502 / 9017.418 · P1][trunk-h100] |
| chr1.fa | ACEAPEX v2 / 12 --ra (64 KiB) | [59,726,813 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-chr1.jsonl#L1) | [23.520 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-chr1.jsonl#L1) | [104.161 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-chr1.jsonl#L2) | [20.108 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-chr1.jsonl#L3) | N/S | N/S | [48.867 / 79.565 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-chr1.jsonl#L4) | [75.763 / 104.782 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-chr1.jsonl#L5) | N/S | N/S |
| chr1.fa | BGZF / 3 | [80,538,274 · P1][trunk-chr1] | [31.716 · P1][trunk-chr1] | [503.329 · P1][trunk-chr1] | [51.469 · P1][trunk-chr1] | N/S | N/S | [132.203 / 265.804 · P1][trunk-chr1] | [264.514 / 274.089 · P1][trunk-chr1] | N/S | N/S |
| chr1.fa | Zstd-seekable / 3 | [80,693,943 · P1][trunk-chr1] | [31.777 · P1][trunk-chr1] | [201.049 · P1][trunk-chr1-retry] | [27.683 · P1][trunk-chr1] | N/S | N/S | [50.590 / 101.636 · P1][trunk-chr1] | [102.873 / 110.216 · P1][trunk-chr1] | N/S | N/S |
| chr1.fa | nvCOMP Zstd | [80,119,664 · P1][trunk-h100] | [31.551 · P1][trunk-h100] | N/S | N/S | [7.450 · P1][trunk-h100] | [9.569 · P1][trunk-h100] | N/S | N/S | N/S | N/S |
| chr1.fa | nvCOMP LZ4 | [165,324,800 · P1][trunk-h100] | [65.105 · P1][trunk-h100] | N/S | N/S | [4.950 · P1][trunk-h100] | [9.304 · P1][trunk-h100] | N/S | N/S | N/S | N/S |
| chr1.fa | nvCOMP ANS | [91,112,704 · P1][trunk-h100] | [35.880 · P1][trunk-h100] | N/S | N/S | [0.277 · P1][trunk-h100] | [2.686 · P1][trunk-h100] | N/S | N/S | N/S | N/S |
| clean.fastq | ACEAPEX v2 / 12 | [334,919,494 · P1][trunk-fastq] | [25.012 · P1][trunk-fastq] | [771.279 · P1][trunk-fastq] | [189.853 · P1][trunk-fastq-retry] | [56.677 · P1][trunk-h100] | [65.478 · P1][trunk-h100] | [1716.956 / 2639.564 · P1][trunk-fastq] | [1732.309 / 2829.059 · P1][trunk-fastq] | [52351.181 / 54626.950 · P1][trunk-h100] | [52402.351 / 54632.925 · P1][trunk-h100] |
| clean.fastq | ACEAPEX v2 / 12 --ra (64 KiB) | [347,063,362 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-fastq.jsonl#L1) | [25.919 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-fastq.jsonl#L1) | [859.524 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-fastq.jsonl#L2) | [136.214 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-fastq.jsonl#L3) | N/S | N/S | [88.938 / 162.623 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-fastq.jsonl#L4) | [159.357 / 172.367 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-fastq.jsonl#L5) | N/S | N/S |
| clean.fastq | BGZF / 3 | [367,468,147 · P1][trunk-fastq] | [27.443 · P1][trunk-fastq] | [2548.798 · P1][trunk-fastq] | [254.525 · P1][trunk-fastq] | N/S | N/S | [120.561 / 246.122 · P1][trunk-fastq] | [242.976 / 267.141 · P1][trunk-fastq] | N/S | N/S |
| clean.fastq | Zstd-seekable / 3 | [347,914,306 · P1][trunk-fastq] | [25.982 · P1][trunk-fastq] | [792.675 · P1][trunk-fastq] | [96.421 · P1][trunk-fastq] | N/S | N/S | [33.651 / 68.493 · P1][trunk-fastq-retry] | [69.561 / 77.831 · P1][trunk-fastq] | N/S | N/S |
| clean.fastq | nvCOMP Zstd | [360,021,984 · P1][trunk-h100] | [26.887 · P1][trunk-h100] | N/S | N/S | [14.831 · P1][trunk-h100] | [24.327 · P1][trunk-h100] | N/S | N/S | N/S | N/S |
| clean.fastq | nvCOMP LZ4 | [614,099,552 · P1][trunk-h100] | [45.861 · P1][trunk-h100] | N/S | N/S | [12.174 · P1][trunk-h100] | [28.383 · P1][trunk-h100] | N/S | N/S | N/S | N/S |
| clean.fastq | nvCOMP ANS | [742,753,520 · P1][trunk-h100] | [55.469 · P1][trunk-h100] | N/S | N/S | [1.493 · P1][trunk-h100] | [21.084 · P1][trunk-h100] | N/S | N/S | N/S | N/S |

**Trade-offs:** on the measured CPU snapshots, `--ra` has the lowest accepted p50 and p99 for both read sizes on chr1. Zstd-seekable leads the four FASTQ region cells and full FASTQ decode at sixteen threads. All three measured nvCOMP paths completed the original ACEAPEX v2 H100 full decode sooner in both timing modes. GPU region timings are available for the original ACEAPEX profile.

**Pending:** GPU measurement of the `--ra` profile. [Monthly CPU refresh][trunk-monthly].

## Capability map

✓ = published check or measurement for the linked profile; ✗ = tested, did not meet the named condition; — = no result for this profile in the cited reports. A blank claim is not a statement about what a format can do. The sources in each row cover different workloads.

| Codec or method | Region read | Search without full target decode | Parallel decode, one archive | GPU decode | Identical archive across tested threads and runners | One archive on CPU and GPU |
|---|---|---|---|---|---|---|
| ACEAPEX v2 / 12 | ✓ [CPU and H100][trunk-results] · [RA CPU][ra-results] | — | ✓ [CPU decode][trunk-results] | ✓ [H100 receipt][trunk-h100] | — | ✓ [archive SHA-256][trunk-results] |
| ACEAPEX fast 3 | ✓ [region][region] | — | — | — | ✓ [archive][repro] | — |
| ACEAPEX interactive 2 | ✓ [region][region] | — | — | — | ✓ [archive][repro] | — |
| ACEAPEX (parallel pilot) | — | — | ✓ [pilot][pilot] | — | — | — |
| zstd-seekable 3 | ✓ [region][region] | — | — | — | ✓ [across runners; one writer thread tested][repro] | — |
| BGZF | ✓ [region][region] | — | ✓ [pilot][pilot] | — | ✓ [archive][repro] | — |
| rapidgzip | ✓ [region][region] | — | ✓ [pilot][pilot] | — | — | — |
| xz | ✓ [XZ adapter results][xz] | — | ✓ [pilot][pilot] | — | ✗ [one-thread archive differs][repro] | — |
| panvram parse (refrel3) | — | ✓ [search][search] | — | — | ✗ [refrel3 archive differs on Ubuntu ARM64][repro] | — |
| Your codec (community) | — | — | — | — | — | — |

The parallel pilot reports its own pinned ACEAPEX configuration. For a separate open profile and external GPU runs, see [imported Colab evidence][gpu]. The accepted v2 CPU/H100 table above uses its own pinned configuration.

## Help us get it right

If a setting, number, source link or explanation needs correcting, please use the [result or documentation issue template][correction]. If a real workload is missing, [tell us what decision you need to make][workload]. A run link or a short example helps, but you do not need to run the benchmark to report a problem. Thank you for helping make the comparisons useful.

## Rules and disclosure

Compare like-for-like rows in the same run and runner. Include mandatory indexes and sidecars in stored size. The nightly publisher withholds a table that misses A/A or byte-exact gates; an independently accepted table may still publish. See [measurement method][method] and [provenance][provenance] for scope and pinned versions. **ACEAPEX is developed by the author of this benchmark.**

Code: [Apache-2.0][license]. Measurements: [CC BY 4.0][data-license]. Cite the [project record][citation] and the measured run.

[region]: https://github.com/yasha1971-coder/hw-apex-bench/blob/8fe4145b05a4d299be51269a70bffac96d7178c8/evidence/region-check/DENSITY_PARETO.md
[pilot]: https://github.com/yasha1971-coder/hw-apex-bench/blob/c235c5baeb5137047cb736774aa070bdb5ec3b7e/evidence/bench-auto-2/REVISION.md#2--parallel-single-archive-decompression
[search]: https://github.com/yasha1971-coder/hw-apex-bench/blob/c235c5baeb5137047cb736774aa070bdb5ec3b7e/evidence/bench-auto-2/REVISION.md#4--exact-23-mer-search
[repro]: https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/48253676624/artifacts/16260413308
[xz]: https://github.com/yasha1971-coder/hw-apex-bench/blob/c235c5baeb5137047cb736774aa070bdb5ec3b7e/README.md#example-pick-frontier--chrx
[gpu]: https://github.com/yasha1971-coder/hw-apex-bench/blob/c235c5baeb5137047cb736774aa070bdb5ec3b7e/docs/RESULTS/GPU_OPEN_20260929.md
[workload]: https://github.com/yasha1971-coder/hw-apex-bench/issues/new?template=workload.md
[correction]: https://github.com/yasha1971-coder/hw-apex-bench/issues/new?template=result-question.md
[method]: https://github.com/yasha1971-coder/hw-apex-bench/blob/main/docs/METHOD.md
[provenance]: https://github.com/yasha1971-coder/hw-apex-bench/blob/main/docs/PROVENANCE.md
[license]: https://github.com/yasha1971-coder/hw-apex-bench/blob/main/LICENSE
[data-license]: https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/LICENSE
[citation]: https://github.com/yasha1971-coder/hw-apex-bench/blob/main/CITATION.cff
[trunk-results]: https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/RESULTS.md
[trunk-chr1]: https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-chr1.jsonl
[trunk-chr1-retry]: https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-chr1-retry1.jsonl
[trunk-fastq]: https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-fastq.jsonl
[trunk-fastq-retry]: https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-fastq-retry1.jsonl
[trunk-h100]: https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json

[ra-results]: https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/RA_RESULTS.md
[trunk-monthly]: https://github.com/yasha1971-coder/hw-apex-bench/actions/workflows/trunk-gpu-monthly.yml
