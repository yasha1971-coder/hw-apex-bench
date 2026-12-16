# Latest results (nightly)

Run started at 2026-12-16T14:37:25Z UTC · benchmark commit `858e23f008b79a1145111e8704ef2d85f357111a`.

[Run and runner receipts](https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/49821883456) · [H100 and CPU thread results](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-gpu-vram-1/RESULTS.md)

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
| ubuntu-24.04 | 1 | 0.79% |  | Published |
| ubuntu-24.04 | 4 | 0.94% | +27939.07% | Published |
| ubuntu-24.04-arm | 1 | 0.40% |  | Published |
| ubuntu-24.04-arm | 4 | 0.88% | +23323.85% | Published |
| macos-15 | 1 | 2.23% |  | Published; some cells have no verdict |
| macos-15 | 4 | 2.35% | +29182.54% | Published |

## 1 · Region Pareto points for 4 KiB reads

### ubuntu-24.04

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.202 | 1.833 | 3084.500 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 8.312 | 8.863 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 1.978 | 3.966 | 9996.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 4.917 | 9.895 | 35976.000 | 65536.000 | 16.000 | Yes |  |

### ubuntu-24.04-arm

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.600 | 1.768 | 3084.500 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 8.703 | 9.207 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 2.559 | 5.088 | 9996.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 5.760 | 11.407 | 35976.000 | 65536.000 | 16.000 | Yes |  |

### macos-15

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| No verdict (timing withheld): A/A 56.45%, 37.26%, 52.59%. Pareto pending for this grid. | 16 | — | — | — | — | — | — | — | — | — |
| No verdict (timing withheld): A/A 10.02%, 15.80%, 27.84%. Pareto pending for this grid. | 64 | — | — | — | — | — | — | — | — | — |

## 4 · Exact 23-mer search

### ubuntu-24.04

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 222.264 | 136.367 | 1358.999 | 13600.670 | 13823.596 | n/a | n/a | 53,144,543 |  |
| zstdcat \| rg | 0.000 | 177.225 | 1894.849 | 21473.183 | 21473.183 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 248.378 | 2577.247 | 28476.769 | 28476.769 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 19.783 | 329.445 | 5848.949 | 5848.949 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 7.259 | 0.064 | 3.822 | 94.405 | 101.561 | 8073.166 | 0.145 | 17,291,309 | Yes |

### ubuntu-24.04-arm

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 360.078 | 143.957 | 1431.620 | 14323.091 | 14681.974 | n/a | n/a | 53,144,542 |  |
| zstdcat \| rg | 0.000 | 136.784 | 1479.055 | 16960.926 | 16960.926 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 219.984 | 2307.822 | 25595.638 | 25595.638 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 29.977 | 410.087 | 6432.334 | 6432.334 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 6.276 | 0.074 | 4.010 | 102.727 | 109.272 | 10773.055 | 0.169 | 17,291,309 | Yes |

### macos-15

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 348.562 | 339.757 | 3394.431 | 34831.006 | 35152.611 | n/a | n/a | 53,144,543 |  |
| zstdcat \| rg | 0.000 | 195.098 | 1256.656 | 14594.967 | 14594.967 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 336.734 | 2981.775 | 36090.230 | 36090.230 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 75.513 | 921.249 | 11422.258 | 11422.258 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 17.284 | 0.092 | 4.067 | 102.760 | 123.248 | 15902.068 | 0.166 | 17,291,309 | Yes |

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
