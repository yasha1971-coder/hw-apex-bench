# Latest results (nightly)

Run started at 2026-12-21T10:54:30Z UTC · benchmark commit `497575f203aa9671504797bef4b19ea57ccc1c9a`.

[Run and runner receipts](https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/50784826722) · [H100 and CPU thread results](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-gpu-vram-1/RESULTS.md) · [Genomic storage, CPU and H100 results](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-trunk-gpu-1/RESULTS.md) · [Genomic CPU region-access profile](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-trunk-gpu-2/RA_RESULTS.md)

Search uses all of UCSC hg38 chr22, with hg19 chr22 as panvram's reference. Files are warm. Compare rows within a runner. Region uses 4 KiB requests on the deterministic 24 MiB fixture, equal independent block sizes, one open reader and the compressed archive in RAM. Stored bytes include all required indexes. The p50 and p99 fronts compare stored bytes and latency across all three block sizes. Compressed traffic counts RAM reads, FAST payload spans, or interactive encoded chunks fetched on cache misses. Decoded bytes are corpus output before clipping, including extra blocks decoded by the reader. FM-index build time is one-time setup. Loading a saved index precedes each query series. Extract uses three 4 KiB locations and excludes load and query time.

## Forecast vs. run

| Axis | Forecast | Probability | Fact |
| --- | --- | --- | --- |
| 1 | At least one zstd-seekable point on each front on at least two runners | 85% | HIT (3/3) |
| 4 | Panvram beats a streaming pipeline and raw rg leads at 100 queries on at least two runners | 70% | HIT (2/3) |
| 4 | FM-index 100-query time ≤ 0.1× raw rg on at least two runners | 90% | HIT (3/3) |

## A/A and pilot screen

| Runner | Axis | A/A gap | Measured difference | Outcome |
| --- | --- | --- | --- | --- |
| ubuntu-24.04 | 1 | 0.65% |  | Published |
| ubuntu-24.04 | 4 | 0.94% | +26185.04% | Published |
| ubuntu-24.04-arm | 1 | 1.10% |  | Published |
| ubuntu-24.04-arm | 4 | 0.01% | +28950.75% | Published |
| macos-15 | 1 | 2.97% |  | Published |
| macos-15 | 4 | 3.60% | +27688.05% | Published |

## 1 · Region Pareto points for 4 KiB reads

### ubuntu-24.04

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.111 | 1.303 | 3084.500 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 8.150 | 9.031 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 1.818 | 3.865 | 9996.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 4.386 | 8.704 | 35976.000 | 65536.000 | 16.000 | Yes | Yes |

### ubuntu-24.04-arm

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.132 | 1.284 | 3084.500 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 7.742 | 8.171 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 1.744 | 3.476 | 9996.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 4.114 | 8.087 | 35976.000 | 65536.000 | 16.000 | Yes | Yes |

### macos-15

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.292 | 1.959 | 0.000 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 9.792 | 28.250 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 2.000 | 7.417 | 0.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 4.833 | 10.709 | 0.000 | 65536.000 | 16.000 | Yes | Yes |

## 4 · Exact 23-mer search

### ubuntu-24.04

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 220.606 | 116.448 | 1151.813 | 11484.313 | 11701.470 | n/a | n/a | 53,144,543 |  |
| zstdcat \| rg | 0.000 | 154.946 | 1606.621 | 18309.743 | 18309.743 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 238.934 | 2515.043 | 27426.025 | 27426.025 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 28.968 | 329.910 | 5576.903 | 5576.903 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 6.877 | 0.082 | 4.148 | 97.641 | 104.341 | 6899.081 | 0.162 | 17,291,309 | Yes |

### ubuntu-24.04-arm

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 381.536 | 110.062 | 1092.220 | 10936.569 | 11315.869 | n/a | n/a | 53,144,542 |  |
| zstdcat \| rg | 0.000 | 110.477 | 1220.316 | 14629.264 | 14629.264 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 195.703 | 2074.476 | 23282.925 | 23282.925 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 30.080 | 411.559 | 6548.299 | 6548.299 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 4.727 | 0.054 | 3.087 | 75.419 | 80.146 | 5720.083 | 0.156 | 17,291,309 | Yes |

### macos-15

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 386.329 | 393.539 | 3748.287 | 36939.476 | 37325.805 | n/a | n/a | 53,144,543 |  |
| zstdcat \| rg | 0.000 | 144.217 | 1240.018 | 15888.241 | 15888.241 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 333.753 | 3330.922 | 35969.339 | 35969.339 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 79.201 | 735.890 | 10357.465 | 10357.465 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 13.050 | 0.092 | 4.092 | 121.274 | 134.323 | 10146.182 | 0.180 | 17,291,309 | Yes |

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
| ubuntu-24.04 | Linux-7.0.0-1018-aws-x86_64-with-glibc2.39 | 4 | 4e56a51f59dcef6111f6c649d3f00456337de532825096402f1d1548b305deb4 | 292914196668b049e0db93ef46c2460c2381ae8a49be8696837daf5a8ac13752 |
| ubuntu-24.04-arm | Linux-7.0.0-1020-azure-aarch64-with-glibc2.39 | 4 | 4e56a51f59dcef6111f6c649d3f00456337de532825096402f1d1548b305deb4 | 292914196668b049e0db93ef46c2460c2381ae8a49be8696837daf5a8ac13752 |
| macos-15 | macOS-15.8.3-arm64-arm-64bit | 3 | 4e56a51f59dcef6111f6c649d3f00456337de532825096402f1d1548b305deb4 | 292914196668b049e0db93ef46c2460c2381ae8a49be8696837daf5a8ac13752 |
