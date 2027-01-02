# Latest results (nightly)

Run started at 2027-01-02T10:36:59Z UTC · benchmark commit `572757380c4e5fa36bf8cdde5e634cc8c8b4f3b6`.

[Run and runner receipts](https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/53285606347) · [H100 and CPU thread results](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-gpu-vram-1/RESULTS.md) · [Genomic storage, CPU and H100 results](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-trunk-gpu-1/RESULTS.md) · [Genomic CPU region-access profile](https://github.com/yasha1971-coder/hw-apex-bench/blob/main/evidence/hw-trunk-gpu-2/RA_RESULTS.md)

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
| ubuntu-24.04 | 1 | 1.27% |  | Published |
| ubuntu-24.04 | 4 | 0.20% | +26407.40% | Published |
| ubuntu-24.04-arm | 1 | 0.21% |  | Published |
| ubuntu-24.04-arm | 4 | 0.89% | +26044.06% | Published |
| macos-15 | 1 | 3.61% |  | Published; some cells have no verdict |
| macos-15 | 4 | 4.57% | +29791.87% | Published |

## 1 · Region Pareto points for 4 KiB reads

### ubuntu-24.04

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.444 | 1.640 | 3084.500 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 10.684 | 11.654 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 2.256 | 4.636 | 9996.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 5.845 | 11.710 | 35976.000 | 65536.000 | 16.000 | Yes |  |

### ubuntu-24.04-arm

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ACEAPEX fast 3 | 4 | 15,191,135 | 60.364 | 1.604 | 1.760 | 3084.500 | 8192.000 | 2.000 | Yes | Yes |
| zstd-seekable 3 | 4 | 11,593,863 | 46.070 | 8.700 | 9.313 | 1313.500 | 8192.000 | 2.000 | Yes | Yes |
| ACEAPEX fast 3 | 16 | 14,313,872 | 56.878 | 2.528 | 5.064 | 9996.000 | 16384.000 | 4.000 | Yes | Yes |
| ACEAPEX fast 3 | 64 | 13,819,328 | 54.913 | 5.697 | 11.305 | 35976.000 | 65536.000 | 16.000 | Yes |  |

### macos-15

| Codec | Block KiB | Stored bytes incl. index | Stored % of raw | p50 µs | p99 µs | Median compressed B/read | Median decoded B/read | Decoded/request | Pareto p50 | Pareto p99 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| No verdict (timing withheld): A/A 6.38%, 6.72%, 53.70%. Pareto pending for this grid. | 16 | — | — | — | — | — | — | — | — | — |

## 4 · Exact 23-mer search

### ubuntu-24.04

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 277.453 | 157.709 | 1560.436 | 15628.255 | 15907.624 | n/a | n/a | 53,144,543 |  |
| zstdcat \| rg | 0.000 | 193.687 | 2069.942 | 23559.597 | 23559.597 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 295.442 | 3141.232 | 34868.532 | 34868.532 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 27.602 | 399.769 | 7075.686 | 7075.686 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 8.621 | 0.097 | 5.233 | 123.083 | 131.543 | 9067.360 | 0.208 | 17,291,309 | Yes |

### ubuntu-24.04-arm

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 356.221 | 143.461 | 1428.818 | 14287.615 | 14643.836 | n/a | n/a | 53,144,542 |  |
| zstdcat \| rg | 0.000 | 132.855 | 1426.050 | 16575.297 | 16575.297 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 215.688 | 2274.764 | 25295.609 | 25295.609 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 29.442 | 398.888 | 6322.883 | 6322.883 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 6.082 | 0.055 | 3.671 | 90.672 | 96.755 | 8959.218 | 0.169 | 17,291,309 | Yes |

### macos-15

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Build, ms | Extract 4 KiB, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 346.527 | 342.020 | 3654.317 | 35728.082 | 36067.769 | n/a | n/a | 53,144,543 |  |
| zstdcat \| rg | 0.000 | 112.227 | 1259.789 | 15520.992 | 15520.992 | n/a | n/a | 10,634,490 | Yes |
| xzcat \| rg | 0.000 | 317.475 | 3258.952 | 36267.675 | 36267.675 | n/a | n/a | 10,018,992 | Yes |
| rg (raw) | 0.000 | 71.215 | 659.190 | 9792.498 | 9792.498 | n/a | n/a | 50,818,469 |  |
| SDSL FM-index | 14.652 | 0.088 | 3.986 | 105.298 | 121.330 | 10042.046 | 0.169 | 17,291,309 | Yes |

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
