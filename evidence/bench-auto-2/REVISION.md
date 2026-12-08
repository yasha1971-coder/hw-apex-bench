# Compressed Access Benchmark

Region and parallel decoding use the 24 MiB deterministic fixture. Search uses all of UCSC hg38 chr22, with hg19 chr22 as panvram's reference. Files are warm. Compare rows within a runner and worker count. The macOS runner has three vCPUs. Axis 2 main timings include process startup, input and output. The ACEAPEX audit is a separately instrumented in-process decode probe. RAM-copy MB/s counts one-direction useful bytes.

## Forecast vs. revision run

| Axis | Forecast | Probability | Fact |
| --- | --- | --- | --- |
| 1 | rapidgzip p50 above zstd-seekable on at least two runners | 85% | HIT (3/3) |
| 2 | Four ACEAPEX threads active, 4/1 below 1.5×, and faster RAM copy on at least two runners | 85% | HIT (3/3) |
| 4 | Panvram beats a streaming pipeline and raw rg leads at 100 queries on at least two runners | 70% | HIT (2/3) |

## A/A and pilot screen

| Runner | Axis | A/A gap | Measured difference | Outcome |
| --- | --- | --- | --- | --- |
| ubuntu-24.04 | 1 | 0.66% | +3873.65% | Published |
| ubuntu-24.04 | 2 | 0.00% | +197.06% | Published |
| ubuntu-24.04 | 4 | 1.15% | +384.35% | Published |
| ubuntu-24.04-arm | 1 | 0.22% | +3282.28% | Published |
| ubuntu-24.04-arm | 2 | 0.02% | +276.76% | Published |
| ubuntu-24.04-arm | 4 | 1.40% | +298.75% | Published |
| macos-15 | 1 | 2.96% | +3570.13% | Published |
| macos-15 | 2 | 2.18% | +159.34% | Published |
| macos-15 | 4 | 1.06% | +266.06% | Published |

## 1 · Persistent 4 KiB reads

### ubuntu-24.04

| Codec | p50 µs | p99 µs | Stored bytes | Pareto |
| --- | --- | --- | --- | --- |
| aceapex | 4.375 | 8.892 | 13,819,328 | Yes |
| zstd-seekable | 47.733 | 98.535 | 11,939,615 | Yes |
| bgzf | 173.847 | 357.865 | 12,813,282 |  |
| rapidgzip | 104.201 | 226.525 | 25,481,609 |  |

### ubuntu-24.04-arm

| Codec | p50 µs | p99 µs | Stored bytes | Pareto |
| --- | --- | --- | --- | --- |
| aceapex | 5.736 | 11.416 | 13,819,328 | Yes |
| zstd-seekable | 47.986 | 96.044 | 11,939,615 | Yes |
| bgzf | 152.582 | 310.628 | 12,813,282 |  |
| rapidgzip | 194.007 | 393.312 | 25,481,609 |  |

### macos-15

| Codec | p50 µs | p99 µs | Stored bytes | Pareto |
| --- | --- | --- | --- | --- |
| aceapex | 4.854 | 10.917 | 13,819,328 | Yes |
| zstd-seekable | 55.479 | 221.667 | 11,939,615 | Yes |
| bgzf | 89.458 | 185.833 | 12,813,282 | Yes |
| rapidgzip | 178.167 | 834.250 | 25,481,609 |  |

## 2 · Parallel single-archive decompression

### ubuntu-24.04 · 1 worker

| Codec | D MB/s | × vs. one worker | Stored bytes | Pareto |
| --- | --- | --- | --- | --- |
| aceapex | 1563.501 | 1.000 | 13,384,494 | Yes |
| xz | 81.668 | 1.000 | 11,119,400 | Yes |
| bgzf | 387.648 | 1.000 | 12,807,098 |  |
| rapidgzip | 440.080 | 1.000 | 12,760,570 |  |
| pzstd | 1330.990 | 1.000 | 11,439,892 | Yes |
| kanzi | 219.792 | 1.000 | 13,181,051 |  |
| bsc | 34.497 | 1.000 | 10,888,050 | Yes |

### ubuntu-24.04 · 2 workers

| Codec | D MB/s | × vs. one worker | Stored bytes | Pareto |
| --- | --- | --- | --- | --- |
| aceapex | 1676.357 | 1.072 | 13,384,494 | Yes |
| xz | 160.861 | 1.970 | 11,119,400 | Yes |
| bgzf | 652.622 | 1.684 | 12,807,098 |  |
| rapidgzip | 390.732 | 0.888 | 12,760,570 |  |
| pzstd | 1330.486 | 1.000 | 11,439,892 | Yes |
| kanzi | 436.842 | 1.988 | 13,181,051 |  |
| bsc | 68.122 | 1.975 | 10,888,050 | Yes |

### ubuntu-24.04 · 4 workers

| Codec | D MB/s | × vs. one worker | Stored bytes | Pareto |
| --- | --- | --- | --- | --- |
| aceapex | 1685.522 | 1.078 | 13,384,494 | Yes |
| xz | 242.605 | 2.971 | 11,119,400 | Yes |
| bgzf | 991.275 | 2.557 | 12,807,098 |  |
| rapidgzip | 418.779 | 0.952 | 12,760,570 |  |
| pzstd | 1631.027 | 1.225 | 11,439,892 | Yes |
| kanzi | 550.681 | 2.505 | 13,181,051 |  |
| bsc | 96.326 | 2.792 | 10,888,050 | Yes |

### ubuntu-24.04-arm · 1 worker

| Codec | D MB/s | × vs. one worker | Stored bytes | Pareto |
| --- | --- | --- | --- | --- |
| aceapex | 1287.544 | 1.000 | 13,384,494 | Yes |
| xz | 59.334 | 1.000 | 11,119,400 | Yes |
| bgzf | 442.155 | 1.000 | 12,807,098 |  |
| rapidgzip | 300.300 | 1.000 | 12,760,570 |  |
| pzstd | 969.664 | 1.000 | 11,439,892 | Yes |
| kanzi | 259.812 | 1.000 | 13,181,051 |  |
| bsc | 38.760 | 1.000 | 10,888,050 | Yes |

### ubuntu-24.04-arm · 2 workers

| Codec | D MB/s | × vs. one worker | Stored bytes | Pareto |
| --- | --- | --- | --- | --- |
| aceapex | 1380.545 | 1.072 | 13,384,494 | Yes |
| xz | 117.536 | 1.981 | 11,119,400 | Yes |
| bgzf | 837.544 | 1.894 | 12,807,098 |  |
| rapidgzip | 312.567 | 1.041 | 12,760,570 |  |
| pzstd | 1235.976 | 1.275 | 11,439,892 | Yes |
| kanzi | 492.070 | 1.894 | 13,181,051 |  |
| bsc | 76.385 | 1.971 | 10,888,050 | Yes |

### ubuntu-24.04-arm · 4 workers

| Codec | D MB/s | × vs. one worker | Stored bytes | Pareto |
| --- | --- | --- | --- | --- |
| aceapex | 1431.366 | 1.112 | 13,384,494 | Yes |
| xz | 206.047 | 3.473 | 11,119,400 | Yes |
| bgzf | 1230.234 | 2.782 | 12,807,098 |  |
| rapidgzip | 411.057 | 1.369 | 12,760,570 |  |
| pzstd | 1396.622 | 1.440 | 11,439,892 | Yes |
| kanzi | 699.371 | 2.692 | 13,181,051 |  |
| bsc | 146.035 | 3.768 | 10,888,050 | Yes |

### macos-15 · 1 worker

| Codec | D MB/s | × vs. one worker | Stored bytes | Pareto |
| --- | --- | --- | --- | --- |
| aceapex | 1087.536 | 1.000 | 13,384,494 | Yes |
| xz | 45.990 | 1.000 | 11,119,400 | Yes |
| bgzf | 590.103 | 1.000 | 12,807,098 |  |
| rapidgzip | 178.301 | 1.000 | 12,760,570 |  |
| pzstd | 672.720 | 1.000 | 11,439,892 | Yes |
| kanzi | 188.494 | 1.000 | 13,181,051 |  |
| bsc | 22.575 | 1.000 | 10,888,050 | Yes |

### macos-15 · 2 workers

| Codec | D MB/s | × vs. one worker | Stored bytes | Pareto |
| --- | --- | --- | --- | --- |
| aceapex | 1303.377 | 1.198 | 13,384,494 | Yes |
| xz | 88.489 | 1.924 | 11,119,400 | Yes |
| bgzf | 1019.165 | 1.727 | 12,807,098 | Yes |
| rapidgzip | 200.738 | 1.126 | 12,760,570 |  |
| pzstd | 992.745 | 1.476 | 11,439,892 | Yes |
| kanzi | 280.930 | 1.490 | 13,181,051 |  |
| bsc | 42.272 | 1.873 | 10,888,050 | Yes |

### macos-15 · 4 workers

| Codec | D MB/s | × vs. one worker | Stored bytes | Pareto |
| --- | --- | --- | --- | --- |
| aceapex | 1095.196 | 1.007 | 13,384,494 |  |
| xz | 108.299 | 2.355 | 11,119,400 | Yes |
| bgzf | 1104.881 | 1.872 | 12,807,098 | Yes |
| rapidgzip | 275.587 | 1.546 | 12,760,570 |  |
| pzstd | 829.311 | 1.233 | 11,439,892 | Yes |
| kanzi | 407.683 | 2.163 | 13,181,051 |  |
| bsc | 58.545 | 2.593 | 10,888,050 | Yes |

## 4 · Exact 23-mer search

### ubuntu-24.04

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 236.082 | 117.849 | 1173.631 | 11720.555 | 11956.637 | 53,144,543 |  |
| zstdcat | rg | 0.000 | 164.363 | 1716.266 | 19120.439 | 19120.439 | 10,634,490 | Yes |
| xzcat | rg | 0.000 | 249.737 | 2589.491 | 28306.337 | 28306.337 | 10,018,992 | Yes |
| rg (raw) | 0.000 | 32.531 | 335.342 | 5844.243 | 5844.243 | 50,818,469 | Yes |

### ubuntu-24.04-arm

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 356.084 | 144.244 | 1432.252 | 14338.330 | 14696.398 | 53,144,542 |  |
| zstdcat | rg | 0.000 | 136.757 | 1442.412 | 16583.744 | 16583.744 | 10,634,490 | Yes |
| xzcat | rg | 0.000 | 221.744 | 2300.094 | 25382.968 | 25382.968 | 10,018,992 | Yes |
| rg (raw) | 0.000 | 29.528 | 403.471 | 6365.699 | 6365.699 | 50,818,469 | Yes |

### macos-15

| Codec | Load / index, ms | 1 query, ms | 10 queries, ms | 100 queries, ms | Setup + 100, ms | Stored bytes | Pareto |
| --- | --- | --- | --- | --- | --- | --- | --- |
| panvram parse | 381.118 | 404.275 | 4127.155 | 38607.077 | 38964.152 | 53,144,543 |  |
| zstdcat | rg | 0.000 | 142.575 | 1342.608 | 15645.861 | 15645.861 | 10,634,490 | Yes |
| xzcat | rg | 0.000 | 327.898 | 3135.128 | 37268.896 | 37268.896 | 10,018,992 | Yes |
| rg (raw) | 0.000 | 70.853 | 680.964 | 10644.317 | 10644.317 | 50,818,469 | Yes |

## ACEAPEX worker audit and RAM-copy ceiling

| Runner | Budget | Blocks | Block KiB | Threads with CPU time | Thread CPU sample, ms | Process CPU / wall | Audit-only D MB/s | RAM copy MB/s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ubuntu-24.04 | 1 | 24 | 1024 | 1 | 2.541 | 1.00 | 12204.8 | 9328.1 |
| ubuntu-24.04 | 2 | 24 | 1024 | 2 | 1.996, 2.006 | 1.95 | 23149.7 | 20760.2 |
| ubuntu-24.04 | 4 | 24 | 1024 | 4 | 1.069, 1.082, 1.120, 1.136 | 3.79 | 23556.0 | 22203.4 |
| ubuntu-24.04-arm | 1 | 24 | 1024 | 1 | 3.474 | 1.00 | 8390.0 | 19664.5 |
| ubuntu-24.04-arm | 2 | 24 | 1024 | 2 | 1.754, 1.787 | 1.93 | 14180.1 | 40031.1 |
| ubuntu-24.04-arm | 4 | 24 | 1024 | 4 | 0.882, 0.902, 0.903, 0.996 | 3.55 | 26001.5 | 78763.2 |
| macos-15 | 1 | 24 | 1024 | 1 | 8.859 | 0.99 | 7244.0 | 15214.4 |
| macos-15 | 2 | 24 | 1024 | 2 | 4.208, 4.346 | 1.65 | 10677.3 | 18677.5 |
| macos-15 | 4 | 24 | 1024 | 4 | 1.293, 2.041, 2.770, 5.605 | 2.66 | 14580.6 | 24316.4 |

## Pinned competitors

| Tool | Version or commit |
| --- | --- |
| ACEAPEX | 90ebb29ca7f100802cec5ca57e5e2868d6c1aac6 |
| panvram psearch | 83a32a9b6a7fb375fa992404f59da77d9b868940 |
| zstd, zstd-seekable, pzstd | 1.5.7 / f8745da6ff1ad1e7bab384bd1f9d742439278e99 |
| refrel3 v1 encoder | d68995137cd26689b266964828a7cd79a1588293 |
| xz | 5.8.1 / a522a226545730551f7e7c2685fab27cf567746c |
| htslib/BGZF | 1.22.1 |
| rapidgzip | 0.16.2 |
| Kanzi C++ | 2.5.0 / d9066c662c17031233c482404930d772f209080a |
| bsc | 3.4.0 / 4d823bc57ca1ae6d39a74b244646ee545ff0dcea |
| ripgrep | 15.1.0 |

## Runner receipts

| Runner | OS / architecture | vCPUs | 24 MiB fixture SHA-256 | chr22 text SHA-256 |
| --- | --- | --- | --- | --- |
| ubuntu-24.04 | Linux-7.0.0-1018-aws-x86_64-with-glibc2.39 | 4 | 4e56a51f59dcef6111f6c649d3f00456337de532825096402f1d1548b305deb4 | 292914196668b049e0db93ef46c2460c2381ae8a49be8696837daf5a8ac13752 |
| ubuntu-24.04-arm | Linux-7.0.0-1020-azure-aarch64-with-glibc2.39 | 4 | 4e56a51f59dcef6111f6c649d3f00456337de532825096402f1d1548b305deb4 | 292914196668b049e0db93ef46c2460c2381ae8a49be8696837daf5a8ac13752 |
| macos-15 | macOS-15.8.2-arm64-arm-64bit | 3 | 4e56a51f59dcef6111f6c649d3f00456337de532825096402f1d1548b305deb4 | 292914196668b049e0db93ef46c2460c2381ae8a49be8696837daf5a8ac13752 |

## Run provenance

- [Accepted GitHub Actions run, attempt 2](https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/48115658268/attempts/2)
- [Sortable HTML and raw batches](https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/48115658268/artifacts/16193648770)
- Benchmark source `1633a407c4e7e70a09dc1f6f8eb86ec45ea097f1`, forecast `25a104c`. Read [the revision calibration](../../benchmarks/compressed-access/REVISION_CALIBRATION.md) for the audit amendment and SHA-pinned workload method.
- [Attempt 1](https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/48115658268/attempts/1) withheld the report after macOS region A/A gaps of 6.124%, 45.581% and 7.305%. Attempt 2 reran only macOS and the publisher. The two accepted Linux receipts came from attempt 1.
- All 100 queries were independently checked on each runner. The shared workload has 6,239 hits and ten absent queries across 50,818,468 bases. [UCSC hg38 chromosomes](https://hgdownload.soe.ucsc.edu/goldenpath/hg38/chromosomes/) · [UCSC hg19 chromosomes](https://hgdownload.cse.ucsc.edu/goldenpath/hg19/chromosomes/).
- The 128 MiB copy reference and the resident 24 MiB instrumented decode have different working sets. The x86-64 four-worker audit exceeds its RAM-copy reference. Competitive D uses the end-to-end uninstrumented table.
- SHA-256 results.json `b315a2d5656fc55cfdb855a4b69b30112909dd64328eebf1a293e64fd507c062`.
- SHA-256 index.html `bdb8622c6f1711e96c8157b53f35cf6ee70f8f8318cd8a38cffeae60167c36e0`.
