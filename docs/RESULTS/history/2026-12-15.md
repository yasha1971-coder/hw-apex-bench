# Latest results (nightly)

Run started at 2026-12-15T23:29:02Z UTC · benchmark commit `858e23f008b79a1145111e8704ef2d85f357111a`.

[Run and runner receipts](https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/49674169750) · [H100 and CPU thread results](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-gpu-vram-1/RESULTS.md)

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
| ubuntu-24.04 | 1 | 3.54% |  | Published |
| ubuntu-24.04 | 4 | 0.69% | +26913.21% | Published |
| ubuntu-24.04-arm | 1 | 0.73% |  | Published |
| ubuntu-24.04-arm | 4 | 0.65% | +28617.44% | Published |
| macos-15 | 1 | 1.94% |  | Published |
| macos-15 | 4 | 2.07% | +31271.52% | Published |

## 1 · Region Pareto points for 4 KiB reads

### ubuntu-24.04

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.468 | 1.646 | 3084.500 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 9.994 | 10.873 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 2.164 | 4.398 | 9996.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 5.726 | 11.359 | 35976.000 | 65536.000 | 16.000 | Yes |  |

### ubuntu-24.04-arm

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.154 | 1.284 | 3084.500 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 7.793 | 8.212 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 1.752 | 3.500 | 9996.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 4.109 | 8.076 | 35976.000 | 65536.000 | 16.000 | Yes | Yes |

### macos-15

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.291 | 1.667 | 0.000 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 11.624 | 21.375 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| BGZF | 4 | 12,311,543 | 48.922 | 10.229 | 17.083 | 4096.000 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 2.041 | 4.416 | 0.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 5.125 | 9.834 | 0.000 | 65536.000 | 16.000 | Yes | Yes |

## 4 · Exact 23-mer search

### ubuntu-24.04

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 265.383 | 148.610 | 1473.566 | 14947.326 | 15212.709 | n/a | n/a | 53,144,543 |  |
| zstdcat \| rg | 0.000 | 192.779 | 2017.922 | 23238.745 | 23238.745 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 294.277 | 3107.660 | 33937.946 | 33937.946 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 26.865 | 382.049 | 6739.167 | 6739.167 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 8.348 | 0.095 | 4.865 | 117.287 | 125.635 | 9844.684 | 0.202 | 17,291,309 | Yes |

### ubuntu-24.04-arm

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 380.883 | 110.504 | 1099.485 | 10982.195 | 11364.273 | n/a | n/a | 53,144,542 |  |
| zstdcat \| rg | 0.000 | 111.130 | 1223.906 | 14663.187 | 14663.187 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 198.227 | 2087.954 | 23410.872 | 23410.872 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 30.363 | 415.548 | 6588.717 | 6588.717 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 4.719 | 0.054 | 3.095 | 76.791 | 81.521 | 5805.311 | 0.158 | 17,291,309 | Yes |

### macos-15

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 363.118 | 361.905 | 3683.511 | 38284.119 | 38647.237 | n/a | n/a | 53,144,543 |  |
| zstdcat \| rg | 0.000 | 134.480 | 1175.399 | 15455.133 | 15455.133 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 331.176 | 3541.733 | 37214.996 | 37214.996 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 97.245 | 810.730 | 11955.314 | 11955.314 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 14.951 | 0.098 | 4.922 | 112.077 | 123.192 | 9681.775 | 0.171 | 17,291,309 | Yes |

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
