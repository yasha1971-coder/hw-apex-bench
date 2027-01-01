# Latest results (nightly)

Run started at 2026-12-31T11:17:18Z UTC · benchmark commit `01a0d1284c44a074546675044dd9cbd4f4fb701e`.

[Run and runner receipts](https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/52954905051) · [H100 and CPU thread results](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-gpu-vram-1/RESULTS.md) · [Genomic storage, CPU and H100 results](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-trunk-gpu-1/RESULTS.md) · [Genomic CPU region-access profile](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-trunk-gpu-2/RA_RESULTS.md)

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
| ubuntu-24.04 | 1 | 1.50% |  | Published |
| ubuntu-24.04 | 4 | 0.82% | +27795.41% | Published |
| ubuntu-24.04-arm | 1 | 0.15% |  | Published |
| ubuntu-24.04-arm | 4 | 0.17% | +25185.92% | Published |
| macos-15 | 1 | 1.19% |  | Published |
| macos-15 | 4 | 3.62% | +33091.77% | Published |

## 1 · Region Pareto points for 4 KiB reads

### ubuntu-24.04

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.382 | 1.883 | 3084.500 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 9.098 | 9.824 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 2.163 | 4.417 | 9996.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 5.188 | 10.465 | 35976.000 | 65536.000 | 16.000 | Yes |  |

### ubuntu-24.04-arm

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.576 | 1.720 | 3084.500 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 8.680 | 9.168 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 2.552 | 5.088 | 9996.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 5.697 | 11.489 | 35976.000 | 65536.000 | 16.000 | Yes |  |

### macos-15

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.333 | 1.584 | 0.000 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 9.667 | 12.333 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 2.000 | 4.334 | 0.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 5.125 | 26.125 | 0.000 | 65536.000 | 16.000 | Yes |  |

## 4 · Exact 23-mer search

### ubuntu-24.04

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 234.101 | 143.041 | 1425.560 | 14267.823 | 14499.408 | n/a | n/a | 53,144,543 |  |
| zstdcat \| rg | 0.000 | 192.634 | 2043.888 | 23006.754 | 23006.754 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 263.437 | 2799.916 | 30904.602 | 30904.602 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 21.460 | 349.530 | 6222.558 | 6222.558 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 8.055 | 0.082 | 4.197 | 102.976 | 110.787 | 9151.983 | 0.159 | 17,291,309 | Yes |

### ubuntu-24.04-arm

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 356.361 | 144.111 | 1434.640 | 14324.133 | 14681.456 | n/a | n/a | 53,144,542 |  |
| zstdcat \| rg | 0.000 | 133.376 | 1424.781 | 16452.165 | 16452.165 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 217.259 | 2295.681 | 25283.337 | 25283.337 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 29.570 | 405.522 | 6383.807 | 6383.807 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 5.876 | 0.059 | 3.728 | 94.114 | 99.990 | 10315.755 | 0.173 | 17,291,309 | Yes |

### macos-15

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 356.021 | 333.608 | 3487.255 | 33974.042 | 34281.591 | n/a | n/a | 53,144,543 |  |
| zstdcat \| rg | 0.000 | 112.176 | 1127.106 | 14394.222 | 14394.222 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 286.197 | 3049.591 | 35876.897 | 35876.897 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 81.817 | 673.131 | 9532.817 | 9532.817 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 9.941 | 0.088 | 3.807 | 96.210 | 108.090 | 15096.507 | 0.164 | 17,291,309 | Yes |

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
