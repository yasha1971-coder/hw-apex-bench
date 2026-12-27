# Latest results (nightly)

Run started at 2026-12-18T09:51:21Z UTC · benchmark commit `48bc52123bfb1d14f6c0b08410182fe64f984ae3`.

[Run and runner receipts](https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/50270198174) · [H100 and CPU thread results](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-gpu-vram-1/RESULTS.md) · [Genomic storage, CPU and H100 results](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-trunk-gpu-1/RESULTS.md)

Search uses all of UCSC hg38 chr22, with hg19 chr22 as panvram's reference. Files are warm. Compare rows within a runner. Region uses 4 KiB requests on the deterministic 24 MiB fixture, equal independent block sizes, one open reader and the compressed archive in RAM. Stored bytes include all required indexes. The p50 and p99 fronts compare stored bytes and latency across all three block sizes. Compressed traffic counts RAM reads, FAST payload spans, or interactive encoded chunks fetched on cache misses. Decoded bytes are corpus output before clipping, including extra blocks decoded by the reader. FM-index build time is one-time setup. Loading a saved index precedes each query series. Extract uses three 4 KiB locations and excludes load and query time.

## Forecast vs. run

| Axis | Forecast | Probability | Fact |
| --- | --- | --- | --- |
| 1 | At least one zstd-seekable point on each front on at least two runners | 85% | INCOMPLETE (A/A) |
| 4 | Panvram beats a streaming pipeline and raw rg leads at 100 queries on at least two runners | 70% | HIT (2/3) |
| 4 | FM-index 100-query time ≤ 0.1× raw rg on at least two runners | 90% | HIT (3/3) |

## A/A and pilot screen

| Runner | Axis | A/A gap | Measured difference | Outcome |
| --- | --- | --- | --- | --- |
| ubuntu-24.04 | 1 | 0.90% |  | Published |
| ubuntu-24.04 | 4 | 1.90% | +29097.96% | Published |
| ubuntu-24.04-arm | 1 | 0.42% |  | Published |
| ubuntu-24.04-arm | 4 | 0.12% | +23977.82% | Published |
| macos-15 | 1 | 1.04% |  | Published; some cells have no verdict |
| macos-15 | 4 | 3.23% | +34044.89% | Published |

## 1 · Region Pareto points for 4 KiB reads

### ubuntu-24.04

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.793 | 3.146 | 3084.500 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 11.000 | 11.592 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 3.116 | 6.302 | 9996.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 7.865 | 16.961 | 35976.000 | 65536.000 | 16.000 | Yes |  |

### ubuntu-24.04-arm

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.600 | 1.792 | 3084.500 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 8.652 | 9.120 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 2.552 | 5.096 | 9996.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 5.760 | 11.384 | 35976.000 | 65536.000 | 16.000 | Yes |  |

### macos-15

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| No verdict (timing withheld): A/A 53.53%, 5.61%, 54.99%. Pareto pending for this grid. | 64 | — | — | — | — | — | — | — | — | — |

## 4 · Exact 23-mer search

### ubuntu-24.04

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 272.495 | 160.262 | 1593.450 | 15932.770 | 16205.265 | n/a | n/a | 53,144,543 |  |
| zstdcat \| rg | 0.000 | 208.284 | 2217.850 | 25128.734 | 25128.734 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 291.922 | 3071.483 | 33772.223 | 33772.223 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 22.694 | 378.360 | 6827.141 | 6827.141 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 8.946 | 0.078 | 4.456 | 106.720 | 115.666 | 9858.673 | 0.172 | 17,291,309 | Yes |

### ubuntu-24.04-arm

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 356.650 | 144.100 | 1433.803 | 14333.481 | 14692.063 | n/a | n/a | 53,144,542 |  |
| zstdcat \| rg | 0.000 | 134.578 | 1462.479 | 16826.578 | 16826.578 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 220.544 | 2307.324 | 25546.578 | 25546.578 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 29.790 | 408.506 | 6423.209 | 6423.209 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 5.784 | 0.066 | 3.878 | 100.316 | 106.100 | 10925.006 | 0.169 | 17,291,309 | Yes |

### macos-15

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 363.272 | 385.087 | 3605.869 | 39604.710 | 39938.225 | n/a | n/a | 53,144,543 |  |
| zstdcat \| rg | 0.000 | 126.002 | 1370.655 | 15403.045 | 15403.045 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 305.189 | 3153.011 | 37068.086 | 37068.086 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 84.480 | 765.902 | 11199.906 | 11199.906 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 16.620 | 0.102 | 4.057 | 106.088 | 116.967 | 9384.320 | 0.169 | 17,291,309 | Yes |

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
