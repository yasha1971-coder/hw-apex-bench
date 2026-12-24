# Latest results (nightly)

Run started at 2026-12-24T10:42:33Z UTC · benchmark commit `26b6f0fb8d5947e11e193ae05a98d2d38bfb4cef`.

[Run and runner receipts](https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/51568027509) · [H100 and CPU thread results](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-gpu-vram-1/RESULTS.md) · [Genomic storage, CPU and H100 results](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-trunk-gpu-1/RESULTS.md) · [Genomic CPU region-access profile](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-trunk-gpu-2/RA_RESULTS.md)

Search uses all of UCSC hg38 chr22, with hg19 chr22 as panvram's reference. Files are warm. Compare rows within a runner. Region uses 4 KiB requests on the deterministic 24 MiB fixture, equal independent block sizes, one open reader and the compressed archive in RAM. Stored bytes include all required indexes. The p50 and p99 fronts compare stored bytes and latency across all three block sizes. Compressed traffic counts RAM reads, FAST payload spans, or interactive encoded chunks fetched on cache misses. Decoded bytes are corpus output before clipping, including extra blocks decoded by the reader. FM-index build time is one-time setup. Loading a saved index precedes each query series. Extract uses three 4 KiB locations and excludes load and query time.

## Forecast vs. run

| Axis | Forecast | Probability | Fact |
| --- | --- | --- | --- |
| 1 | At least one zstd-seekable point on each front on at least two runners | 85% | INCOMPLETE (A/A) |
| 4 | Panvram beats a streaming pipeline and raw rg leads at 100 queries on at least two runners | 70% | HIT (3/3) |
| 4 | FM-index 100-query time ≤ 0.1× raw rg on at least two runners | 90% | HIT (3/3) |

## A/A and pilot screen

| Runner | Axis | A/A gap | Measured difference | Outcome |
| --- | --- | --- | --- | --- |
| ubuntu-24.04 | 1 | 0.31% |  | Published |
| ubuntu-24.04 | 4 | 0.04% | +28481.52% | Published |
| ubuntu-24.04-arm | 1 | 0.58% |  | Published |
| ubuntu-24.04-arm | 4 | 0.21% | +28865.36% | Published |
| macos-15 | 1 | 4.44% |  | Published; some cells have no verdict |
| macos-15 | 4 | 3.60% | +33664.93% | Published |

## 1 · Region Pareto points for 4 KiB reads

### ubuntu-24.04

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.803 | 3.156 | 3084.500 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 10.910 | 12.133 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 3.106 | 6.252 | 9996.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 7.854 | 15.910 | 35976.000 | 65536.000 | 16.000 | Yes |  |

### ubuntu-24.04-arm

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.148 | 1.312 | 3084.500 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 7.761 | 8.179 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 1.748 | 3.463 | 9996.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 4.148 | 8.096 | 35976.000 | 65536.000 | 16.000 | Yes | Yes |

### macos-15

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| No verdict (timing withheld): A/A 51.70%, 10.65%, 10.76%. Pareto pending for this grid. | 16 | — | — | — | — | — | — | — | — | — |

## 4 · Exact 23-mer search

### ubuntu-24.04

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 272.170 | 159.911 | 1593.439 | 15982.585 | 16256.047 | n/a | n/a | 53,144,543 |  |
| zstdcat \| rg | 0.000 | 207.829 | 2189.620 | 25011.676 | 25011.676 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 289.721 | 3052.808 | 33683.241 | 33683.241 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 22.660 | 378.974 | 6831.118 | 6831.118 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 8.892 | 0.080 | 4.533 | 109.182 | 117.850 | 10199.429 | 0.179 | 17,291,309 | Yes |

### ubuntu-24.04-arm

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 385.092 | 110.320 | 1095.833 | 10959.465 | 11343.930 | n/a | n/a | 53,144,542 |  |
| zstdcat \| rg | 0.000 | 121.611 | 1317.750 | 15606.086 | 15606.086 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 200.187 | 2122.196 | 23662.465 | 23662.465 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 30.334 | 415.643 | 6601.086 | 6601.086 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 5.289 | 0.061 | 3.143 | 76.453 | 81.692 | 7025.832 | 0.157 | 17,291,309 | Yes |

### macos-15

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 354.874 | 372.566 | 3779.355 | 36610.089 | 36964.963 | n/a | n/a | 53,144,543 |  |
| zstdcat \| rg | 0.000 | 119.788 | 1193.274 | 15840.057 | 15840.057 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 283.819 | 3228.129 | 38049.588 | 38049.588 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 77.339 | 706.861 | 10525.963 | 10525.963 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 10.984 | 0.120 | 4.364 | 103.093 | 112.690 | 8619.857 | 0.168 | 17,291,309 | Yes |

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
