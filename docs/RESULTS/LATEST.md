# Latest results (nightly)

Run started at 2027-01-01T11:27:51Z UTC · benchmark commit `6b1296b7c1efb0be679ff96f01bc932657844538`.

[Run and runner receipts](https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/53131974005) · [H100 and CPU thread results](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-gpu-vram-1/RESULTS.md) · [Genomic storage, CPU and H100 results](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-trunk-gpu-1/RESULTS.md) · [Genomic CPU region-access profile](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-trunk-gpu-2/RA_RESULTS.md)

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
| ubuntu-24.04 | 1 | 1.80% |  | Published |
| ubuntu-24.04 | 4 | 0.96% | +26234.51% | Published |
| ubuntu-24.04-arm | 1 | 0.53% |  | Published |
| ubuntu-24.04-arm | 4 | 0.79% | +25419.42% | Published |
| macos-15 | 1 | 3.50% |  | Published; some cells have no verdict |
| macos-15 | 4 | 1.64% | +34107.78% | Published |

## 1 · Region Pareto points for 4 KiB reads

### ubuntu-24.04

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.484 | 1.659 | 3084.500 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 10.614 | 11.995 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 2.611 | 8.175 | 9996.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 5.863 | 11.677 | 35976.000 | 65536.000 | 16.000 | Yes | Yes |

### ubuntu-24.04-arm

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.580 | 1.728 | 3084.500 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 8.672 | 9.184 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 2.560 | 5.080 | 9996.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 5.703 | 11.207 | 35976.000 | 65536.000 | 16.000 | Yes |  |

### macos-15

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| No verdict (timing withheld): A/A 13.14%, 10.32%, 9.79%. Pareto pending for this grid. | 16 | — | — | — | — | — | — | — | — | — |

## 4 · Exact 23-mer search

### ubuntu-24.04

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 283.273 | 160.058 | 1589.386 | 15990.563 | 16274.526 | n/a | n/a | 53,144,543 |  |
| zstdcat \| rg | 0.000 | 200.731 | 2106.609 | 24084.550 | 24084.550 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 307.132 | 3240.694 | 35480.625 | 35480.625 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 28.358 | 424.379 | 7326.738 | 7326.738 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 8.692 | 0.101 | 5.266 | 125.667 | 134.731 | 9942.689 | 0.207 | 17,291,309 | Yes |

### ubuntu-24.04-arm

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 356.980 | 144.134 | 1432.784 | 14329.444 | 14686.276 | n/a | n/a | 53,144,542 |  |
| zstdcat \| rg | 0.000 | 133.649 | 1432.748 | 16486.677 | 16486.677 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 217.642 | 2280.529 | 25283.300 | 25283.300 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 29.562 | 403.773 | 6369.609 | 6369.609 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 6.119 | 0.059 | 3.738 | 93.215 | 99.075 | 10071.901 | 0.175 | 17,291,309 | Yes |

### macos-15

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 357.890 | 361.948 | 3927.218 | 36478.667 | 36829.221 | n/a | n/a | 53,144,543 |  |
| zstdcat \| rg | 0.000 | 154.614 | 1341.664 | 15169.263 | 15169.263 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 331.707 | 3298.773 | 35488.512 | 35488.512 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 64.566 | 659.886 | 10099.692 | 10099.692 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 11.283 | 0.087 | 4.047 | 95.340 | 107.663 | 10110.945 | 0.161 | 17,291,309 | Yes |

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
