# Latest results (nightly)

Run started at 2026-12-28T11:54:27Z UTC · benchmark commit `5a2d712474bbd4b9c6fb2c6c3144d908066e1a69`.

[Run and runner receipts](https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/52289529001) · [H100 and CPU thread results](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-gpu-vram-1/RESULTS.md) · [Genomic storage, CPU and H100 results](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-trunk-gpu-1/RESULTS.md) · [Genomic CPU region-access profile](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-trunk-gpu-2/RA_RESULTS.md)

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
| ubuntu-24.04 | 1 | 1.20% |  | Published |
| ubuntu-24.04 | 4 | 0.92% | +27013.28% | Published |
| ubuntu-24.04-arm | 1 | 0.55% |  | Published |
| ubuntu-24.04-arm | 4 | 0.15% | +24045.37% | Published |
| macos-15 | 1 | 4.00% |  | Published |
| macos-15 | 4 | 2.87% | +25104.92% | Published |

## 1 · Region Pareto points for 4 KiB reads

### ubuntu-24.04

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.131 | 1.308 | 3084.500 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 8.338 | 9.590 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 1.821 | 3.762 | 9996.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 4.375 | 8.641 | 35976.000 | 65536.000 | 16.000 | Yes | Yes |

### ubuntu-24.04-arm

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.603 | 1.816 | 3084.500 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 8.659 | 9.168 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 2.552 | 5.071 | 9996.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 5.815 | 11.551 | 35976.000 | 65536.000 | 16.000 | Yes |  |

### macos-15

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.459 | 11.250 | 0.000 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 19.333 | 24.750 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| BGZF | 4 | 12,311,543 | 48.922 | 10.667 | 44.042 | 4096.000 | 8192.000 | 2.000 | Yes |  |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 2.084 | 17.041 | 0.000 | 16384.000 | 4.000 | Yes | Yes |
| zstd-seekable 3 | 16 | 11,646,596 | 46.279 | 16.917 | 68.083 | 8662.000 | 16384.000 | 4.000 | Yes |  |

## 4 · Exact 23-mer search

### ubuntu-24.04

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 230.505 | 115.464 | 1157.361 | 11605.547 | 11826.716 | n/a | n/a | 53,144,543 |  |
| zstdcat \| rg | 0.000 | 159.398 | 1704.524 | 19146.987 | 19146.987 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 247.965 | 2597.708 | 28389.138 | 28389.138 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 31.736 | 335.815 | 5723.860 | 5723.860 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 6.824 | 0.083 | 4.107 | 98.091 | 104.706 | 7939.636 | 0.160 | 17,291,309 | Yes |

### ubuntu-24.04-arm

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 357.223 | 144.393 | 1435.653 | 14369.897 | 14730.446 | n/a | n/a | 53,144,542 |  |
| zstdcat \| rg | 0.000 | 136.076 | 1471.332 | 16809.010 | 16809.010 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 218.918 | 2309.766 | 25565.114 | 25565.114 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 29.820 | 409.316 | 6425.173 | 6425.173 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 6.046 | 0.063 | 3.899 | 99.779 | 105.880 | 10655.900 | 0.170 | 17,291,309 | Yes |

### macos-15

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 387.990 | 367.600 | 3814.801 | 38469.952 | 38805.022 | n/a | n/a | 53,144,543 |  |
| zstdcat \| rg | 0.000 | 119.768 | 1224.471 | 15775.933 | 15775.933 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 344.420 | 3721.318 | 38860.518 | 38860.518 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 81.854 | 736.273 | 10815.853 | 10815.853 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 15.974 | 0.093 | 4.351 | 134.870 | 154.178 | 12493.446 | 0.184 | 17,291,309 | Yes |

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
