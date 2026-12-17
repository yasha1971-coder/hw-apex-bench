# Latest results (nightly)

Run started at 2026-12-17T10:07:55Z UTC · benchmark commit `858e23f008b79a1145111e8704ef2d85f357111a`.

[Run and runner receipts](https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/50027949099) · [H100 and CPU thread results](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-gpu-vram-1/RESULTS.md)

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
| ubuntu-24.04 | 1 | 3.26% |  | Published |
| ubuntu-24.04 | 4 | 1.07% | +28275.80% | Published |
| ubuntu-24.04-arm | 1 | 0.37% |  | Published |
| ubuntu-24.04-arm | 4 | 1.02% | +22726.05% | Published |
| macos-15 | 1 | 0.45% |  | Published |
| macos-15 | 4 | 0.57% | +34150.19% | Published |

## 1 · Region Pareto points for 4 KiB reads

### ubuntu-24.04

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.804 | 3.186 | 3084.500 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 11.161 | 12.623 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 3.186 | 6.362 | 9996.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 7.885 | 16.020 | 35976.000 | 65536.000 | 16.000 | Yes |  |

### ubuntu-24.04-arm

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.587 | 1.736 | 3084.500 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 8.655 | 9.143 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 2.555 | 5.103 | 9996.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 5.727 | 11.367 | 35976.000 | 65536.000 | 16.000 | Yes |  |

### macos-15

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.250 | 1.458 | 0.000 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 9.771 | 10.584 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| BGZF | 4 | 12,311,543 | 48.922 | 9.333 | 15.792 | 4096.000 | 8192.000 | 2.000 | Yes |  |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 2.000 | 4.459 | 0.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 4.417 | 8.708 | 0.000 | 65536.000 | 16.000 | Yes | Yes |

## 4 · Exact 23-mer search

### ubuntu-24.04

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 275.833 | 163.756 | 1636.601 | 16268.922 | 16545.705 | n/a | n/a | 53,144,543 |  |
| zstdcat \| rg | 0.000 | 212.899 | 2309.149 | 26178.941 | 26178.941 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 297.292 | 3131.424 | 34471.977 | 34471.977 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 23.290 | 382.899 | 6868.883 | 6868.883 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 9.498 | 0.086 | 5.209 | 112.015 | 121.484 | 10292.158 | 0.210 | 17,291,309 | Yes |

### ubuntu-24.04-arm

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 360.189 | 144.230 | 1433.719 | 14362.965 | 14720.420 | n/a | n/a | 53,144,542 |  |
| zstdcat \| rg | 0.000 | 140.841 | 1490.975 | 17137.173 | 17137.173 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 220.446 | 2327.207 | 25620.908 | 25620.908 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 30.028 | 410.815 | 6443.590 | 6443.590 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 6.277 | 0.082 | 4.150 | 105.590 | 112.244 | 10736.508 | 0.170 | 17,291,309 | Yes |

### macos-15

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 310.322 | 324.246 | 3318.193 | 34131.403 | 34433.591 | n/a | n/a | 53,144,543 |  |
| zstdcat \| rg | 0.000 | 82.839 | 1057.871 | 13866.276 | 13866.276 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 264.923 | 2839.957 | 31849.564 | 31849.564 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 45.617 | 607.029 | 9609.071 | 9609.071 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 5.240 | 0.080 | 3.734 | 92.837 | 100.535 | 7043.739 | 0.166 | 17,291,309 | Yes |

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
