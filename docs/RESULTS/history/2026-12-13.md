# Latest results (nightly)

Run started at 2026-12-13T18:02:32Z UTC · benchmark commit `88343e5698b33ac4faa0f02acc88f2749d1c7188`.

[Run and runner receipts](https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/49144245971) · [H100 and CPU thread results](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-gpu-vram-1/RESULTS.md)

Search uses all of UCSC hg38 chr22, with hg19 chr22 as panvram's reference. Files are warm. Compare rows within a runner. Region uses 4 KiB requests on the deterministic 24 MiB fixture, equal independent block sizes, one open reader and the compressed archive in RAM. Stored bytes include all required indexes. The p50 and p99 fronts compare stored bytes and latency across all three block sizes. Compressed traffic counts RAM reads, FAST payload spans, or interactive encoded chunks fetched on cache misses. Decoded bytes are corpus output before clipping, including extra blocks decoded by the reader. FM-index build time is one-time setup. Loading a saved index precedes each query series. Extract uses three 4 KiB locations and excludes load and query time.

## Forecast vs. run

| Axis | Forecast | Probability | Fact |
| --- | --- | --- | --- |
| 1 | At least one zstd-seekable point on each front on at least two runners | 85% | HIT (3/3) |
| 4 | Panvram beats a streaming pipeline and raw rg leads at 100 queries on at least two runners | 70% | HIT (3/3) |
| 4 | FM-index 100-query time ≤ 0.1× raw rg on at least two runners | 90% | HIT (3/3) |

## A/A and pilot screen

| Runner | Axis | A/A gap | Measured difference | Outcome |
| --- | --- | --- | --- | --- |
| ubuntu-24.04 | 1 | 3.21% |  | Published |
| ubuntu-24.04 | 4 | 0.52% | +27336.19% | Published |
| ubuntu-24.04-arm | 1 | 0.54% |  | Published |
| ubuntu-24.04-arm | 4 | 0.20% | +27973.78% | Published |
| macos-15 | 1 | 4.29% |  | Published |
| macos-15 | 4 | 0.67% | +28176.87% | Published |

## 1 · Region Pareto points for 4 KiB reads

### ubuntu-24.04

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.206 | 1.602 | 3084.500 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 8.338 | 8.973 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 1.963 | 3.946 | 9996.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 4.963 | 9.934 | 35976.000 | 65536.000 | 16.000 | Yes |  |

### ubuntu-24.04-arm

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.144 | 1.288 | 3084.500 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 7.806 | 8.212 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 1.752 | 3.512 | 9996.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 4.232 | 8.180 | 35976.000 | 65536.000 | 16.000 | Yes | Yes |

### macos-15

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.333 | 2.541 | 0.000 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 9.875 | 32.291 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 2.542 | 13.583 | 0.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 5.792 | 26.042 | 0.000 | 65536.000 | 16.000 | Yes | Yes |

## 4 · Exact 23-mer search

### ubuntu-24.04

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 222.759 | 136.419 | 1361.669 | 13632.565 | 13855.324 | n/a | n/a | 53,144,543 |  |
| zstdcat \| rg | 0.000 | 179.060 | 1900.311 | 21456.533 | 21456.533 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 245.107 | 2575.641 | 28606.311 | 28606.311 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 20.068 | 330.726 | 5866.118 | 5866.118 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 7.277 | 0.083 | 4.006 | 96.793 | 104.265 | 8212.781 | 0.145 | 17,291,309 | Yes |

### ubuntu-24.04-arm

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 382.407 | 110.529 | 1103.164 | 11018.520 | 11400.928 | n/a | n/a | 53,144,542 |  |
| zstdcat \| rg | 0.000 | 111.084 | 1228.122 | 14701.152 | 14701.152 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 196.019 | 2093.229 | 23395.056 | 23395.056 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 30.250 | 417.024 | 6619.602 | 6619.602 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 4.795 | 0.058 | 3.150 | 78.539 | 83.334 | 6805.370 | 0.158 | 17,291,309 | Yes |

### macos-15

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 384.666 | 366.961 | 3771.183 | 37221.598 | 37576.720 | n/a | n/a | 53,144,543 |  |
| zstdcat \| rg | 0.000 | 163.459 | 1267.119 | 16017.240 | 16017.240 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 340.726 | 3317.497 | 37986.403 | 37986.403 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 93.817 | 764.095 | 10641.342 | 10641.342 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 17.469 | 0.093 | 4.212 | 119.370 | 134.337 | 13006.335 | 0.193 | 17,291,309 | Yes |

## Pinned competitors

| Tool | Version or commit |
| --- | --- |
| ACEAPEX | 90ebb29ca7f100802cec5ca57e5e2868d6c1aac6 |
| panvram psearch | 83a32a9b6a7fb375fa992404f59da77d9b868940 |
| zstd, zstd-seekable | 1.5.7 / f8745da6ff1ad1e7bab384bd1f9d742439278e99 |
| refrel3 v1 encoder | d68995137cd26689b266964828a7cd79a1588293 |
| xz | 5.8.1 / a522a226545730551f7e7c2685fab27cf567746c |
| htslib/BGZF | 1.22.1 |
| rapidgzip | 0.16.2 |
| ripgrep | 15.1.0 |
| SDSL-lite FM-index (GPL-3.0-or-later) | 2.1.1 / 0546faf0552142f06ff4b201b671a5769dd007ad |
| ACEAPEX interactive encoder | ce6b6740c7aae8a01720d615ae024c181b7d52b6 |

## Runner receipts

| Runner | OS / architecture | vCPUs | 24 MiB fixture SHA-256 | chr22 text SHA-256 |
| --- | --- | --- | --- | --- |
| ubuntu-24.04 | Linux-7.0.0-1020-azure-x86_64-with-glibc2.39 | 4 | 4e56a51f59dcef6111f6c649d3f00456337de532825096402f1d1548b305deb4 | 292914196668b049e0db93ef46c2460c2381ae8a49be8696837daf5a8ac13752 |
| ubuntu-24.04-arm | Linux-7.0.0-1020-azure-aarch64-with-glibc2.39 | 4 | 4e56a51f59dcef6111f6c649d3f00456337de532825096402f1d1548b305deb4 | 292914196668b049e0db93ef46c2460c2381ae8a49be8696837daf5a8ac13752 |
| macos-15 | macOS-15.8.3-arm64-arm-64bit | 3 | 4e56a51f59dcef6111f6c649d3f00456337de532825096402f1d1548b305deb4 | 292914196668b049e0db93ef46c2460c2381ae8a49be8696837daf5a8ac13752 |
