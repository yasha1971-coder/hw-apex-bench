# Latest results (nightly)

Run started at 2026-12-19T09:27:08Z UTC · benchmark commit `a64f2b9ed5fd3d30f23c4aa18725a108c5e2c036`.

[Run and runner receipts](https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/50470725765) · [H100 and CPU thread results](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-gpu-vram-1/RESULTS.md) · [Genomic storage, CPU and H100 results](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-trunk-gpu-1/RESULTS.md) · [Genomic CPU region-access profile](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-trunk-gpu-2/RA_RESULTS.md)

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
| ubuntu-24.04 | 1 | 1.25% |  | Published |
| ubuntu-24.04 | 4 | 0.33% | +28572.94% | Published |
| ubuntu-24.04-arm | 1 | 0.64% |  | Published |
| ubuntu-24.04-arm | 4 | 0.24% | +24952.16% | Published |
| macos-15 | 1 | 0.85% |  | Published |
| macos-15 | 4 | 0.88% | +24412.96% | Published |

## 1 · Region Pareto points for 4 KiB reads

### ubuntu-24.04

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.202 | 1.622 | 3084.500 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 8.303 | 8.904 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 1.972 | 3.976 | 9996.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 4.907 | 10.015 | 35976.000 | 65536.000 | 16.000 | Yes |  |

### ubuntu-24.04-arm

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.576 | 1.744 | 3084.500 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 8.675 | 9.175 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 2.556 | 5.088 | 9996.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 5.687 | 11.184 | 35976.000 | 65536.000 | 16.000 | Yes |  |

### macos-15

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.291 | 1.542 | 0.000 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 9.958 | 14.250 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 5.667 | 11.917 | 0.000 | 16384.000 | 4.000 |  | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 5.375 | 24.709 | 0.000 | 65536.000 | 16.000 | Yes |  |

## 4 · Exact 23-mer search

### ubuntu-24.04

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 223.624 | 136.269 | 1360.444 | 13586.597 | 13810.926 | n/a | n/a | 53,144,543 |  |
| zstdcat \| rg | 0.000 | 182.367 | 1913.898 | 21523.588 | 21523.588 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 248.662 | 2581.259 | 28522.246 | 28522.246 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 19.878 | 328.444 | 5855.950 | 5855.950 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 7.576 | 0.073 | 3.690 | 91.729 | 99.474 | 7984.009 | 0.146 | 17,291,309 | Yes |

### ubuntu-24.04-arm

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 358.041 | 143.723 | 1430.253 | 14320.359 | 14677.369 | n/a | n/a | 53,144,542 |  |
| zstdcat \| rg | 0.000 | 133.051 | 1429.227 | 16507.037 | 16507.037 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 217.547 | 2289.242 | 25320.695 | 25320.695 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 29.575 | 403.096 | 6374.494 | 6374.494 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 6.007 | 0.058 | 3.727 | 94.894 | 101.072 | 10081.421 | 0.170 | 17,291,309 | Yes |

### macos-15

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 358.941 | 360.108 | 3509.435 | 35300.627 | 35645.111 | n/a | n/a | 53,144,543 |  |
| zstdcat \| rg | 0.000 | 132.221 | 1164.421 | 14970.362 | 14970.362 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 313.437 | 3262.838 | 36205.952 | 36205.952 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 81.792 | 698.276 | 10254.019 | 10254.019 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 21.878 | 0.097 | 5.429 | 125.716 | 147.701 | 13814.850 | 0.168 | 17,291,309 | Yes |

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
