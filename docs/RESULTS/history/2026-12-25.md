# Latest results (nightly)

Run started at 2026-12-25T10:49:02Z UTC · benchmark commit `51c16aebd6b0a46c50ec05c311709c629864816f`.

[Run and runner receipts](https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/51773058843) · [H100 and CPU thread results](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-gpu-vram-1/RESULTS.md) · [Genomic storage, CPU and H100 results](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-trunk-gpu-1/RESULTS.md) · [Genomic CPU region-access profile](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-trunk-gpu-2/RA_RESULTS.md)

Search uses all of UCSC hg38 chr22, with hg19 chr22 as panvram's reference. Files are warm. Compare rows within a runner. Region uses 4 KiB requests on the deterministic 24 MiB fixture, equal independent block sizes, one open reader and the compressed archive in RAM. Stored bytes include all required indexes. The p50 and p99 fronts compare stored bytes and latency across all three block sizes. Compressed traffic counts RAM reads, FAST payload spans, or interactive encoded chunks fetched on cache misses. Decoded bytes are corpus output before clipping, including extra blocks decoded by the reader. FM-index build time is one-time setup. Loading a saved index precedes each query series. Extract uses three 4 KiB locations and excludes load and query time.

## Forecast vs. run

| Axis | Forecast | Probability | Fact |
| --- | --- | --- | --- |
| 1 | At least one zstd-seekable point on each front on at least two runners | 85% | HIT (3/3) |
| 4 | Panvram beats a streaming pipeline and raw rg leads at 100 queries on at least two runners | 70% | INCOMPLETE (A/A) |
| 4 | FM-index 100-query time ≤ 0.1× raw rg on at least two runners | 90% | INCOMPLETE (A/A) |

## A/A and pilot screen

| Runner | Axis | A/A gap | Measured difference | Outcome |
| --- | --- | --- | --- | --- |
| ubuntu-24.04 | 1 | 0.10% |  | Published |
| ubuntu-24.04 | 4 | 0.53% | +29002.83% | Published |
| ubuntu-24.04-arm | 1 | 0.38% |  | Published |
| ubuntu-24.04-arm | 4 | 0.15% | +24106.60% | Published |
| macos-15 | 1 | 2.90% |  | Published |
| macos-15 | 4 | 7.38%, 8.09%, 9.71% |  | No verdict |

## 1 · Region Pareto points for 4 KiB reads

### ubuntu-24.04

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.793 | 3.125 | 3084.500 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 10.991 | 12.293 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 3.106 | 6.262 | 9996.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 7.825 | 15.849 | 35976.000 | 65536.000 | 16.000 | Yes |  |

### ubuntu-24.04-arm

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.592 | 1.784 | 3084.500 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 8.672 | 9.185 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 2.560 | 5.128 | 9996.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 5.796 | 11.569 | 35976.000 | 65536.000 | 16.000 | Yes |  |

### macos-15

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.312 | 2.000 | 0.000 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 9.917 | 30.042 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| BGZF | 4 | 12,311,543 | 48.922 | 10.166 | 17.292 | 4096.000 | 8192.000 | 2.000 |  | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 2.688 | 13.500 | 0.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 5.500 | 20.292 | 0.000 | 65536.000 | 16.000 | Yes |  |

## 4 · Exact 23-mer search

### ubuntu-24.04

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 270.844 | 159.385 | 1590.633 | 15916.101 | 16188.138 | n/a | n/a | 53,144,543 |  |
| zstdcat \| rg | 0.000 | 205.490 | 2189.330 | 24994.246 | 24994.246 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 288.408 | 3049.218 | 33638.838 | 33638.838 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 22.608 | 378.185 | 6821.675 | 6821.675 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 9.004 | 0.077 | 4.467 | 106.572 | 115.586 | 10018.639 | 0.172 | 17,291,309 | Yes |

### ubuntu-24.04-arm

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 360.526 | 144.301 | 1434.567 | 14380.814 | 14742.505 | n/a | n/a | 53,144,542 |  |
| zstdcat \| rg | 0.000 | 147.021 | 1529.329 | 17597.098 | 17597.098 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 221.607 | 2317.688 | 25734.392 | 25734.392 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 29.742 | 406.869 | 6419.546 | 6419.546 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 6.620 | 0.067 | 3.913 | 99.873 | 106.311 | 11131.099 | 0.169 | 17,291,309 | Yes |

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
