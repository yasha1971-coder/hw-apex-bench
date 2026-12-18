# Compressed Access Benchmark

hw-apex-bench measures regional reads, exact search and reproducibility on compressed data. Read each table within its stated input, runner and configuration. If you maintain a codec, [add your codec](#add-your-codec) or tell us which workload would be useful to you.

## Genomic storage, CPU and NVIDIA H100 · HW-TRUNK-GPU-1

**Default-profile snapshot, where ACEAPEX leads.** Smallest archive on both corpora and fastest measured CPU full decode at one thread on both corpora, plus sixteen threads on chr1.

**Default-profile snapshot, where competitors lead.** BGZF and Zstd-seekable have lower measured CPU region latency on both corpora, and Zstd-seekable has the fastest measured CPU region access and sixteen-thread FASTQ full decode. All three measured nvCOMP codecs (Zstd, LZ4 and ANS) have lower H100 full-decode times than ACEAPEX on both corpora in both the resident and H2D-plus-decode paths. ANS has the lowest time in those H100 full-decode columns. ACEAPEX is the only measured H100 region reader here, so that column has no direct competitor verdict.

**Evidence labels.** [P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/RESULTS.md#passport-and-verification) indicates a measurement by this benchmark. P3 would indicate an external result. Every numeric comparison cell below links to its P1 receipt. No P3 numbers enter this table.

**Default-profile measurement scope.** Stored size is for the shared CPU/H100 ACEAPEX archive, the CPU BGZF/Zstd-seekable archives, or the indexed nvCOMP GPU batch container. CPU timings use the pinned library on EPYC 4344P in RAM, with an external frame dispatcher for Zstd-seekable at sixteen threads. H100 timings use the native pinned GPU library, initialized plans and either input resident in VRAM or H2D plus decode. Timed ACEAPEX CPU full decode includes XXH3, and H100 validation runs separately from the timed call.

In the default-profile snapshot, one SHA-256-identified ACEAPEX v2 archive per corpus was tested on both machines. Full decode is in milliseconds. Section p50 / p99 is in microseconds. Stored bytes include the required indexes. `A/A FAIL` or `LOADED` withholds the affected timing and `N/S` marks an unavailable path in this test.

**Region-access profile addition.** CPU-only measurements of level 12 `--ra` with 64 KiB independent blocks at unreleased 2.10 candidate `e39a69600edc22ea075ae68fc1d7adfcd15c40c9` (version header 2.9.3). The default-profile CPU/H100 table retains its original archives and measurements. The RA archive is a separate v2 archive. The new source also changes Zstd frame checksums and CPU XXH3; differences between these snapshots include the source change. GPU cells are marked N/S because this profile has no GPU measurement. Full decode is in ms and region p50 / p99 in µs.

The RA row has the lowest displayed accepted CPU latency for chr1.fa 4 KiB p50, chr1.fa 4 KiB p99, chr1.fa 64 KiB p50, chr1.fa 64 KiB p99.

| Corpus | Codec | Stored B | Stored % | CPU full t1 ms | CPU full t16 ms | H100 full VRAM ms | H100 H2D + decode ms | CPU 4 KiB µs | CPU 64 KiB µs | H100 4 KiB µs | H100 64 KiB µs |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- |
| chr1.fa | ACEAPEX v2 / 12 | [59,414,445 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-chr1.jsonl#L1) | [23.397 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-chr1.jsonl#L1) | [100.635 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-chr1-retry1.jsonl#L2) | [24.798 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-chr1.jsonl#L3) | [12.813 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L62) | [14.356 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L85) | [431.212 / 642.432 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-chr1.jsonl#L4) | [439.460 / 879.871 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-chr1.jsonl#L5) | [7306.855 / 8985.102 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L108) | [7312.502 / 9017.418 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L2121) |
| chr1.fa | ACEAPEX v2 / 12 --ra (64 KiB) | [59,726,813 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-chr1.jsonl#L1) | [23.520 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-chr1.jsonl#L1) | [104.161 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-chr1.jsonl#L2) | [20.108 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-chr1.jsonl#L3) | N/S | N/S | [48.867 / 79.565 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-chr1.jsonl#L4) | [75.763 / 104.782 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-chr1.jsonl#L5) | N/S | N/S |
| chr1.fa | BGZF / 3 | [80,538,274 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-chr1.jsonl#L1) | [31.716 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-chr1.jsonl#L1) | [503.329 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-chr1.jsonl#L6) | [51.469 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-chr1.jsonl#L7) | N/S | N/S | [132.203 / 265.804 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-chr1.jsonl#L8) | [264.514 / 274.089 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-chr1.jsonl#L9) | N/S | N/S |
| chr1.fa | Zstd-seekable / 3 | [80,693,943 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-chr1.jsonl#L1) | [31.777 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-chr1.jsonl#L1) | [201.049 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-chr1-retry1.jsonl#L3) | [27.683 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-chr1.jsonl#L11) | N/S | N/S | [50.590 / 101.636 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-chr1.jsonl#L12) | [102.873 / 110.216 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-chr1.jsonl#L13) | N/S | N/S |
| chr1.fa | nvCOMP Zstd | [80,119,664 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L4134) | [31.551 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L4134) | N/S | N/S | [7.450 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L4134) | [9.569 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L4157) | N/S | N/S | N/S | N/S |
| chr1.fa | nvCOMP LZ4 | [165,324,800 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L4180) | [65.105 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L4180) | N/S | N/S | [4.950 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L4180) | [9.304 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L4203) | N/S | N/S | N/S | N/S |
| chr1.fa | nvCOMP ANS | [91,112,704 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L4226) | [35.880 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L4226) | N/S | N/S | [0.277 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L4226) | [2.686 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L4249) | N/S | N/S | N/S | N/S |
| clean.fastq | ACEAPEX v2 / 12 | [334,919,494 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-fastq.jsonl#L1) | [25.012 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-fastq.jsonl#L1) | [771.279 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-fastq.jsonl#L2) | [189.853 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-fastq-retry1.jsonl#L2) | [56.677 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L4288) | [65.478 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L4311) | [1716.956 / 2639.564 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-fastq.jsonl#L4) | [1732.309 / 2829.059 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-fastq.jsonl#L5) | [52351.181 / 54626.950 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L4334) | [52402.351 / 54632.925 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L6347) |
| clean.fastq | ACEAPEX v2 / 12 --ra (64 KiB) | [347,063,362 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-fastq.jsonl#L1) | [25.919 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-fastq.jsonl#L1) | [859.524 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-fastq.jsonl#L2) | [136.214 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-fastq.jsonl#L3) | N/S | N/S | [88.938 / 162.623 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-fastq.jsonl#L4) | [159.357 / 172.367 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-fastq.jsonl#L5) | N/S | N/S |
| clean.fastq | BGZF / 3 | [367,468,147 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-fastq.jsonl#L1) | [27.443 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-fastq.jsonl#L1) | [2548.798 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-fastq.jsonl#L6) | [254.525 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-fastq.jsonl#L7) | N/S | N/S | [120.561 / 246.122 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-fastq.jsonl#L8) | [242.976 / 267.141 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-fastq.jsonl#L9) | N/S | N/S |
| clean.fastq | Zstd-seekable / 3 | [347,914,306 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-fastq.jsonl#L1) | [25.982 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-fastq.jsonl#L1) | [792.675 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-fastq.jsonl#L10) | [96.421 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-fastq.jsonl#L11) | N/S | N/S | [33.651 / 68.493 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-fastq-retry1.jsonl#L3) | [69.561 / 77.831 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-fastq.jsonl#L13) | N/S | N/S |
| clean.fastq | nvCOMP Zstd | [360,021,984 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L8360) | [26.887 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L8360) | N/S | N/S | [14.831 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L8360) | [24.327 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L8383) | N/S | N/S | N/S | N/S |
| clean.fastq | nvCOMP LZ4 | [614,099,552 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L8406) | [45.861 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L8406) | N/S | N/S | [12.174 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L8406) | [28.383 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L8429) | N/S | N/S | N/S | N/S |
| clean.fastq | nvCOMP ANS | [742,753,520 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L8452) | [55.469 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L8452) | N/S | N/S | [1.493 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L8452) | [21.084 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json#L8475) | N/S | N/S | N/S | N/S |

### RA passport and verification

CPU: AMD EPYC 4344P, RAM archives, pinned core(s). All full decoded SHA-256 values match the original corpus. The 1,000 offset-list and decoded-range SHA-256 values match the retained default-profile measurements. CPU A/A and foreign-process boundary gates are identical. Failed A/A and loaded cells retain their raw evidence and have no accepted latency. The archive SHA-256 values are specific to this profile.

| Corpus | RA archive SHA-256 |
| --- | --- |
| chr1.fa | `4e4658861a947a93cd32d25c7ad7acf6435f4ad68b7c5b4057655d0b720e937c` |
| clean.fastq | `5405868bbca1a2617f54c3eac9b891f606922130a9ce49c432fea83bed758f40` |

### Same-source size control

Default level 12 (1 MiB blocks) and --ra level 12 (64 KiB blocks) encoded the identical inputs with one writer at the same source revision. This control isolates the stored-size difference for the selected flags and source. No default-profile timing was recorded at this revision.

| Corpus | Same-source default B | Default SHA-256 | RA B | RA increase % |
| --- | ---: | --- | ---: | ---: |
| chr1.fa | [59,471,307 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/default-size-control.json) | `7e644da901750ed09ca9bbc720439a9348a0e2eec778ee63bcb9cf7f780d6c7a` | [59,726,813 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-chr1.jsonl#L1) | [+0.430 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/default-size-control.json) |
| clean.fastq | [334,922,226 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/default-size-control.json) | `5b743b52d1b433c8373a70259b15d3605040ffb42f10fd9cec584e0b86042aaf` | [347,063,362 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-fastq.jsonl#L1) | [+3.625 · P1](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/default-size-control.json) |

### Preregistered predictions

- Coordinator point forecast, chr1 4 KiB p50 about 49 µs and size about +0.43%: observed 48.867 µs, +0.526% versus the original v2.9.2 snapshot; the same-source control above isolates the size effect when available.
- HW P80: chr1 p50 <70 µs and original-snapshot stored-byte increase <1%: HIT.
- HW P70: chr1 p99 <120 µs: 79.565 µs, HIT.
- HW P75: FASTQ stored-byte increase >1% versus the original snapshot: +3.626%, HIT.

[Preregistration](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/CALIBRATION.md) · [cpu-ra-chr1.jsonl](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-chr1.jsonl) · [cpu-ra-fastq.jsonl](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/cpu-ra-fastq.jsonl) · [Same-source size-control passport](https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/default-size-control.json)

### Passport and verification

ACEAPEX 2.9.2 `e2cb0463c30d6d3dcce7321cc0ac80f779a09b30`, default v2 level 12, one encoder thread. CPU uses RAM archives on ace-core (AMD EPYC 4344P, Linux 5.15.0-163-generic, schedutil governor) and a 16-logical-CPU affinity for t16. GPU uses NVIDIA H100 80GB HBM3, driver 595.112.07, stock library and nvCOMP 5.3.0.16 with the pinned build. Full GPU rows use prebuilt plans and resident input or pinned host-to-device copy plus decode. Section readers reuse their initialized handles and use the same 1,000 offsets per read length, including both endpoints.
BGZF uses level 3 and the .gzi index. Zstd-seekable uses level 3, 64 KiB checksummed independent frames, and an external frame dispatcher for t16. nvCOMP batch entries include a benchmark container with padding and its index. Timing does not include SHA-256 verification. Each full decode and section has a recorded output digest. CPU/GPU timings have distinct hardware passports.
ACEAPEX uses its checked CPU full-decode entry point with XXH3 in the timed calls. GPU full decode uses flags=0 in timed calls, with plan validation and a separate XXH3 check. The initial CPU harness is pinned at `035e2626ddcb07bbb90d6f6efe277ffef31acd16`; the selective retry adds the cell-selection option while preserving the native binary and archived inputs. Exact compiler flags and binary/source hashes are in the linked receipts.
CPU A/A uses the smaller arm median as denominator (2% t1/sections, 5% t16), with per-cell foreign CPU boundary checks and corpus-start lock admission. GPU A/A uses the mean of the two arm estimators (5%). CPU section p50/p99 is the median across batches, GPU section p50/p99 is pooled across both repeats. Raw timing samples and control fields are in the receipts.

| Corpus | Input B | Input SHA-256 | ACEAPEX archive SHA-256 (CPU = H100) |
| --- | ---: | --- | --- |
| chr1.fa | 253,935,557 | `04ee6db2e94ccc4daddc168453189d8c17a01454ba67ac0443a73a0401408ee0` | `857c0a122392563294881aed06a497bcec46970fe1dfaf141a8f8252743e6406` |
| clean.fastq | 1,339,040,170 | `4904f5398e602a1e7fb0f9490897f7dc2bbf36d4faf045e33dd8d0770284cf60` | `7f2016639479fef9d7d831dc600de49f70d6af920a1a3f4736cd0cae4a8d9d85` |

### Preregistered predictions

- chr1 ACEAPEX is smaller than nvCOMP Zstd and LZ4 (75%): HIT.
- chr1 GPU resident ACEAPEX decode is slower than nvCOMP Zstd and LZ4 (75%): HIT.
- CPU t16 exceeds t1 on both corpora (80%): HIT, measured 4.058x and 4.063x.
- chr1 ACEAPEX 4 KiB CPU p99 exceeds BGZF (65%): HIT, 642.432 vs 265.804 µs.

### Native GPU range boundary

The pinned library selects the covering blocks and their stream-job segments for each request. The shared GPU schedule fixes all descriptor templates before executing those selected segments. Its range scratch allocation consists of the full plan scratch and the range window. No phase-by-phase timing was taken, so the cost of each stage remains unresolved.
[Source: selection](https://github.com/yasha1971-coder/aceapex/blob/e2cb0463c30d6d3dcce7321cc0ac80f779a09b30/src/aceapex_gpu_plan.h#L405-L435) · [Source: fixups and selected execution](https://github.com/yasha1971-coder/aceapex/blob/e2cb0463c30d6d3dcce7321cc0ac80f779a09b30/src/aceapex_gpu_lib.cu#L204-L260)

- chr1.fa: 806,209,280 B whole-decode scratch, 808,306,688 B for a 4 KiB range.
- clean.fastq: 2,467,017,728 B whole-decode scratch, 2,469,115,136 B for a 4 KiB range.

The recorded worker returned status 2 after all decode rows, during its final GPU clock query. The final memory-clock reading is unavailable. The exact original receipt and SHA-256 were retained. All output hashes, both archive identities, per-row A/A tests and the provider teardown independently passed the receipt audit.

Four CPU cells in the initial series had an unrelated CPU process above 10% at a timing boundary. The preregistered selective retry retained the first clean A/A-passing measurement for each of those cells. All initial samples and retry samples are included; the other 20 CPU cells use the initial series.

RunPod controller upper compute estimate USD 0.72. Provider deletion confirmed.

The public receipts preserve all recorded timing samples, control decisions and byte digests. Machine-identifying paths, process identities and unrelated runtime logs are excluded. The original GPU receipt SHA-256 is recorded in the public evidence.

[CPU chr1 receipt](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-chr1.jsonl) · [CPU chr1 retry](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-chr1-retry1.jsonl) · [CPU FASTQ receipt](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-fastq.jsonl) · [CPU FASTQ retry](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-fastq-retry1.jsonl) · [GPU numeric receipt and lifecycle](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json) · [Preregistration](https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/CALIBRATION.md)

## Capability map

✓ = published check or measurement for the linked profile; ✗ = tested, did not meet the named condition; — = no result for this profile in the cited reports. A blank claim is not a statement about what a format can do. The sources in each row cover different workloads.

| Codec or method | Region read | Search without full target decode | Parallel decode, one archive | GPU decode | Identical archive across tested threads and runners | One archive on CPU and GPU |
|---|---|---|---|---|---|---|
| ACEAPEX v2 / 12 | ✓ [P1][trunk-results] | — | ✓ [P1][trunk-results] | ✓ [P1][trunk-results] | — | ✓ [P1][trunk-results] |
| ACEAPEX v2 / 12 --ra (64 KiB) | ✓ [P1][ra-results] | — | ✓ [P1][ra-results] | — | — | — |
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

## Region read

hg38 chr1 FASTA, 16 KiB independent blocks, 4 KiB requests, one persistent reader, resident archives, AMD EPYC 4344P on ace-core. Stored size includes the embedded index and required sidecars. p50 is the median request latency; p99 marks the slow tail. See [REGION-CHECK footprint table and raw samples][region].

| Reader | Stored bytes incl. indexes | Stored / original | p50 (µs) | p99 (µs) |
|---|---:|---:|---:|---:|
| ACEAPEX fast 3 | 215,841,440 | 84.999% | 1.117 | 3.055 |
| zstd-seekable 3 | 83,924,167 | 33.049% | 20.123 | 40.727 |
| ACEAPEX interactive 2 | 60,440,764 | 23.802% | 24.145 | 49.293 |
| BGZF | 82,512,968 | 32.494% | 35.196 | 70.763 |
| rapidgzip | 82,512,968 | 32.494% | 20.894 | 43.131 |

BGZF and rapidgzip read the same stored stream. The table describes resident access, not cold storage I/O.

[Plain gzip / rapidgzip, 256 KiB and 4 MiB](https://github.com/yasha1971-coder/hw-apex-bench/blob/f794319ccde5d67961f09a5889c87511ec08e297/evidence/hw-rapidgz-1/RESULTS.md): a separate test following the rapidgzip maintainer’s suggestion.

## Search chr22

UCSC hg38 chr22, warm files, Ubuntu x86-64. The published protocol uses the same 100 exact 23-mer queries for each method; all 6,239 matches were checked against the byte-search oracle. Load and cumulative query time are separate. The streaming pipelines decompress on each query; the panvram row includes its reference in stored bytes. [BENCH-AUTO-2 revision, exact-search table][search].

| Method | Load / index (ms) | 100 queries (ms) | Setup + 100 (ms) | Stored bytes |
|---|---:|---:|---:|---:|
| rg (raw) | 0.000 | 5,844.243 | 5,844.243 | 50,818,469 |
| panvram parse | 236.082 | 11,720.555 | 11,956.637 | 53,144,543 |
| zstdcat → rg | 0.000 | 19,120.439 | 19,120.439 | 10,634,490 |
| xzcat → rg | 0.000 | 28,306.337 | 28,306.337 | 10,018,992 |

## Reproducibility

The archive check compares stored size and SHA-256, separately from checking the restored bytes. “Across runners” means Ubuntu x86-64, Ubuntu ARM64 and macOS ARM64 at the same requested writer thread count. [BENCH-AUTO-3, published report, `TABLE.md`][repro] · [run #15][repro-run] · [method][repro-method].

| Writer / reader | Within each runner, requested threads | Across runners, same requested thread count |
|---|---|---|
| ACEAPEX fast 3 | Equal at 1 / 2 / 4 / 8 | Equal |
| ACEAPEX interactive 2 | Equal at 1 / 2 / 4 / 8 | Equal |
| zstd 3 | Equal at 1 / 2 / 4 / 8 | Equal |
| zstd-seekable 3 | One writer thread tested | Equal at 1 |
| xz 3 | 1 differs from 2 / 4 / 8; the latter three match | Equal |
| BGZF 3 | Equal at 1 / 2 / 4 / 8 | Equal |
| refrel3 | Equal at 1 / 2 / 4 / 8 | Ubuntu ARM64 archive differs by one byte in size |
| SDSL FM-index | One writer thread tested | Equal at 1 |
| rapidgzip | Reader only | — |

## Planned

The accepted v2 table above covers G1–G3 and the compressed-transfer path from G4 on its two genomic inputs. The following scopes describe further comparisons. The parallel single-archive pilot remains available separately.

- **G1 · One archive on CPU and GPU:** verify that both decoders return identical bytes.
- **G2 · Decode in VRAM:** measure decode with compressed input and output resident on the GPU.
- **G3 · Region from VRAM:** read requested regions without full decode; report window latency and throughput.
- **G4 · Over PCIe:** compare compressed transfer plus GPU decode with raw transfer.
- **G5 · VRAM capacity:** report the working set that fits with compressed resident data.
- **P · Parallel single-archive decode:** record worker scaling with the same archived input and documented timing boundaries.

## Nightly runs

[Live scheduled runs][nightly]. Snapshot checked on 2026-12-11 UTC; manual previews do not count as nightly runs.

| Scheduled run | GitHub Actions status | Published output |
|---|---|---|
| [#24 · 2026-12-11][night24] | Failed: core macOS A/A exceeded 5% on all three attempts | Core publisher skipped; extended publisher succeeded |
| [#17 · 2026-12-10][night17] | Failed: macOS axes 9/10 | Core table published; extended table skipped |
| [#16 · 2026-12-09][night16] | Failed: macOS axes 9/10 | Core table published; extended table skipped |

[PR #108][dns] restored the chr1 download path. [PR #112][aa112] kept the
5% A/A gate and byte checks. In the extended macOS job, if the A/A retries
are exhausted, that region cell reports status without timings, and the
incomplete grid has no Pareto labels. The core job is separate.

**Manual checks (not nightly):** [#22][check22] passed axes 9/10 on all three
runners; publication was skipped. [#23][check23] passed both publication jobs.

## Add your codec

1. Use the [working XZ adapter][adapter-example] and the [adapter contract][adapters] to prepare `codecs/NAME.sh`. Pin the upstream version and declare supported axes, dependent files and required indexes.
2. On Linux, run `./run.sh --check codecs/NAME.sh`. See [the first-run guide][quick] for prerequisites. This checks byte-exact restoration and supported reads without timing.
3. [Open a PR in hw-apex-bench][prs] with the qualification receipt, what your adapter supports and the workload you want us to compare. If you want to discuss the scope first, use the [workload issue template][workload].
4. We can agree on a shared input, settings and runner before measurement. A passing adapter check does not automatically add the codec to the nightly matrix; published rows link the specific accepted run.

## Help us get it right

If a setting, number, source link or explanation needs correcting, please use the [result or documentation issue template][correction]. If a real workload is missing, [tell us what decision you need to make][workload]. A run link or a short example helps, but you do not need to run the benchmark to report a problem. Thank you for helping make the comparisons useful.

## Rules and disclosure

Compare like-for-like rows in the same run and runner. Include mandatory indexes and sidecars in stored size. The nightly publisher withholds a table that misses A/A or byte-exact gates; an independently accepted table may still publish. See [measurement method][method] and [provenance][provenance] for scope and pinned versions. **ACEAPEX is developed by the author of this benchmark.**

Code: [Apache-2.0][license]. Measurements: [CC BY 4.0][data-license]. Cite the [project record][citation] and the measured run.

[region]: https://github.com/yasha1971-coder/hw-apex-bench/blob/8fe4145b05a4d299be51269a70bffac96d7178c8/evidence/region-check/DENSITY_PARETO.md
[pilot]: https://github.com/yasha1971-coder/hw-apex-bench/blob/c235c5baeb5137047cb736774aa070bdb5ec3b7e/evidence/bench-auto-2/REVISION.md#2--parallel-single-archive-decompression
[search]: https://github.com/yasha1971-coder/hw-apex-bench/blob/c235c5baeb5137047cb736774aa070bdb5ec3b7e/evidence/bench-auto-2/REVISION.md#4--exact-23-mer-search
[repro]: https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/48253676624/artifacts/16260413308
[repro-method]: https://github.com/yasha1971-coder/hw-apex-bench/blob/c235c5baeb5137047cb736774aa070bdb5ec3b7e/benchmarks/compressed-access/EXTENDED_CALIBRATION.md#axis-9--byte-reproducibility
[xz]: https://github.com/yasha1971-coder/hw-apex-bench/blob/c235c5baeb5137047cb736774aa070bdb5ec3b7e/README.md#example-pick-frontier--chrx
[gpu]: https://github.com/yasha1971-coder/hw-apex-bench/blob/c235c5baeb5137047cb736774aa070bdb5ec3b7e/docs/RESULTS/GPU_OPEN_20260929.md
[nightly]: https://github.com/yasha1971-coder/hw-apex-bench/actions/workflows/compressed-access.yml?query=event%3Aschedule
[night17]: https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/48618042912
[night16]: https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/48356227435
[dns]: https://github.com/yasha1971-coder/hw-apex-bench/pull/108
[night24]: https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/48862797324/job/150257961746
[aa112]: https://github.com/yasha1971-coder/hw-apex-bench/pull/112
[check22]: https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/48699060926
[check23]: https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/48741984588
[adapter-example]: https://github.com/yasha1971-coder/hw-apex-bench/blob/main/codecs/xz.sh
[adapters]: https://github.com/yasha1971-coder/hw-apex-bench/blob/main/docs/ADAPTERS.md
[quick]: https://github.com/yasha1971-coder/hw-apex-bench/blob/main/docs/GETTING_STARTED.md
[prs]: https://github.com/yasha1971-coder/hw-apex-bench/pulls
[workload]: https://github.com/yasha1971-coder/hw-apex-bench/issues/new?template=workload.md
[correction]: https://github.com/yasha1971-coder/hw-apex-bench/issues/new?template=result-question.md
[method]: https://github.com/yasha1971-coder/hw-apex-bench/blob/main/docs/METHOD.md
[provenance]: https://github.com/yasha1971-coder/hw-apex-bench/blob/main/docs/PROVENANCE.md
[license]: https://github.com/yasha1971-coder/hw-apex-bench/blob/main/LICENSE
[data-license]: https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/LICENSE
[citation]: https://github.com/yasha1971-coder/hw-apex-bench/blob/main/CITATION.cff
[repro-run]: https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/48253676624

[trunk-results]: https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/RESULTS.md
[trunk-chr1]: https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-chr1.jsonl
[trunk-chr1-retry]: https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-chr1-retry1.jsonl
[trunk-fastq]: https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-fastq.jsonl
[trunk-fastq-retry]: https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/cpu-fastq-retry1.jsonl
[trunk-h100]: https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/evidence/hw-trunk-gpu-1/gpu-public.json
[trunk-monthly]: https://github.com/yasha1971-coder/hw-apex-bench/actions/workflows/trunk-gpu-monthly.yml
[trunk-method]: https://github.com/yasha1971-coder/hw-apex-bench/blob/48397711738966e4cd7bea977ee8d6095a5eaac2/benchmarks/trunk-gpu/README.md

[ra-results]: https://github.com/yasha1971-coder/hw-apex-bench/blob/69b048e146afbf261dc1189acfdb3970b8d38cd7/evidence/hw-trunk-gpu-2/RA_RESULTS.md
