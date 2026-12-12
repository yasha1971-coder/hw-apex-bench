# Compressed Access Benchmark

Results use deterministic synthetic inputs and warm files. Compare rows within a runner and worker count. Four workers on the three-vCPU macOS runner request four workers on three vCPUs. The axis 4 panvram footprint includes the reference. Axis 2 timings include process startup, input and output.

## Forecast vs. first accepted run

| Axis | Forecast | Probability | Fact |
| --- | --- | --- | --- |
| 1 | ≥15% p50 spread on at least one runner | 85% | HIT |
| 2 | ≥15% scaling from one to four workers on at least one Linux runner | 75% | HIT |
| 4 | ≥15% exact-search time spread on at least one runner | 90% | HIT |

## A/A and pilot screen

| Runner | Axis | A/A gap | Measured difference | Outcome |
| --- | --- | --- | --- | --- |
| ubuntu-24.04 | 1 | 0.38% | +3757.86% | Published |
| ubuntu-24.04 | 2 | 0.02% | +193.43% | Published |
| ubuntu-24.04 | 4 | 0.65% | +466.31% | Published |
| ubuntu-24.04-arm | 1 | 0.25% | +2566.00% | Published |
| ubuntu-24.04-arm | 2 | 0.04% | +276.64% | Published |
| ubuntu-24.04-arm | 4 | 0.53% | +439.69% | Published |
| macos-15 | 1 | 0.11% | +1705.59% | Published |
| macos-15 | 2 | 3.75% | +172.28% | Published |
| macos-15 | 4 | 0.61% | +247.10% | Published |

## 1 · Persistent 4 KiB reads

### ubuntu-24.04

| Codec | Stored bytes | p50 µs | p99 µs | Pareto |
| --- | --- | --- | --- | --- |
| aceapex | 13,819,328 | 5.855 | 12.727 | Yes |
| zstd | 11,939,615 | 62.398 | 128.212 | Yes |
| bgzf | 12,813,282 | 225.877 | 461.543 |  |

### ubuntu-24.04-arm

| Codec | Stored bytes | p50 µs | p99 µs | Pareto |
| --- | --- | --- | --- | --- |
| aceapex | 13,819,328 | 5.688 | 11.288 | Yes |
| zstd | 11,939,615 | 47.840 | 99.474 | Yes |
| bgzf | 12,813,282 | 151.642 | 309.228 |  |

### macos-15

| Codec | Stored bytes | p50 µs | p99 µs | Pareto |
| --- | --- | --- | --- | --- |
| aceapex | 13,819,328 | 4.958 | 9.916 | Yes |
| zstd | 11,939,615 | 57.354 | 210.750 | Yes |
| bgzf | 12,813,282 | 89.521 | 317.709 |  |

## 2 · Parallel single-archive decompression

### ubuntu-24.04 · 1 worker

| Codec | Stored bytes | D MB/s | Pareto |
| --- | --- | --- | --- |
| aceapex | 13,384,494 | 953.771 |  |
| xz | 11,119,400 | 62.767 | Yes |
| bgzf | 12,807,098 | 301.653 |  |
| rapidgzip | 12,760,570 | 324.760 |  |
| pzstd | 11,439,892 | 1025.576 | Yes |
| kanzi | 13,181,051 | 174.770 |  |
| bsc | 10,888,050 | 25.496 | Yes |

### ubuntu-24.04 · 2 workers

| Codec | Stored bytes | D MB/s | Pareto |
| --- | --- | --- | --- |
| aceapex | 13,384,494 | 1022.169 | Yes |
| xz | 11,119,400 | 121.659 | Yes |
| bgzf | 12,807,098 | 501.918 |  |
| rapidgzip | 12,760,570 | 291.035 |  |
| pzstd | 11,439,892 | 1006.548 | Yes |
| kanzi | 13,181,051 | 332.469 |  |
| bsc | 10,888,050 | 50.279 | Yes |

### ubuntu-24.04 · 4 workers

| Codec | Stored bytes | D MB/s | Pareto |
| --- | --- | --- | --- |
| aceapex | 13,384,494 | 1030.556 |  |
| xz | 11,119,400 | 184.175 | Yes |
| bgzf | 12,807,098 | 749.972 |  |
| rapidgzip | 12,760,570 | 318.235 |  |
| pzstd | 11,439,892 | 1178.002 | Yes |
| kanzi | 13,181,051 | 411.778 |  |
| bsc | 10,888,050 | 68.316 | Yes |

### ubuntu-24.04-arm · 1 worker

| Codec | Stored bytes | D MB/s | Pareto |
| --- | --- | --- | --- |
| aceapex | 13,384,494 | 1232.693 | Yes |
| xz | 11,119,400 | 59.327 | Yes |
| bgzf | 12,807,098 | 440.214 |  |
| rapidgzip | 12,760,570 | 299.906 |  |
| pzstd | 11,439,892 | 956.416 | Yes |
| kanzi | 13,181,051 | 258.307 |  |
| bsc | 10,888,050 | 38.758 | Yes |

### ubuntu-24.04-arm · 2 workers

| Codec | Stored bytes | D MB/s | Pareto |
| --- | --- | --- | --- |
| aceapex | 13,384,494 | 1331.935 | Yes |
| xz | 11,119,400 | 117.568 | Yes |
| bgzf | 12,807,098 | 840.488 |  |
| rapidgzip | 12,760,570 | 311.199 |  |
| pzstd | 11,439,892 | 1204.290 | Yes |
| kanzi | 13,181,051 | 488.754 |  |
| bsc | 10,888,050 | 76.558 | Yes |

### ubuntu-24.04-arm · 4 workers

| Codec | Stored bytes | D MB/s | Pareto |
| --- | --- | --- | --- |
| aceapex | 13,384,494 | 1427.337 | Yes |
| xz | 11,119,400 | 206.394 | Yes |
| bgzf | 12,807,098 | 1239.853 |  |
| rapidgzip | 12,760,570 | 409.625 |  |
| pzstd | 11,439,892 | 1362.805 | Yes |
| kanzi | 13,181,051 | 708.678 |  |
| bsc | 10,888,050 | 145.980 | Yes |

### macos-15 · 1 worker

| Codec | Stored bytes | D MB/s | Pareto |
| --- | --- | --- | --- |
| aceapex | 13,384,494 | 1249.592 | Yes |
| xz | 11,119,400 | 45.808 | Yes |
| bgzf | 12,807,098 | 570.104 |  |
| rapidgzip | 12,760,570 | 212.558 |  |
| pzstd | 11,439,892 | 803.452 | Yes |
| kanzi | 13,181,051 | 184.259 |  |
| bsc | 10,888,050 | 26.681 | Yes |

### macos-15 · 2 workers

| Codec | Stored bytes | D MB/s | Pareto |
| --- | --- | --- | --- |
| aceapex | 13,384,494 | 1506.005 | Yes |
| xz | 11,119,400 | 88.599 | Yes |
| bgzf | 12,807,098 | 923.236 |  |
| rapidgzip | 12,760,570 | 230.707 |  |
| pzstd | 11,439,892 | 986.599 | Yes |
| kanzi | 13,181,051 | 319.586 |  |
| bsc | 10,888,050 | 45.506 | Yes |

### macos-15 · 4 workers

| Codec | Stored bytes | D MB/s | Pareto |
| --- | --- | --- | --- |
| aceapex | 13,384,494 | 1460.722 | Yes |
| xz | 11,119,400 | 124.727 | Yes |
| bgzf | 12,807,098 | 1057.747 |  |
| rapidgzip | 12,760,570 | 274.002 |  |
| pzstd | 11,439,892 | 1159.374 | Yes |
| kanzi | 13,181,051 | 470.701 |  |
| bsc | 10,888,050 | 63.704 | Yes |

## 4 · Exact 23-mer search

### ubuntu-24.04

| Codec | Stored bytes | ms per cohort | Pareto |
| --- | --- | --- | --- |
| panvram parse | 788,530 | 10.681 |  |
| ripgrep | 1,185,817 | 1.886 | Yes |
| zstdgrep | 256,370 | 4.175 | Yes |

### ubuntu-24.04-arm

| Codec | Stored bytes | ms per cohort | Pareto |
| --- | --- | --- | --- |
| panvram parse | 788,530 | 11.568 |  |
| ripgrep | 1,185,817 | 2.144 | Yes |
| zstdgrep | 256,370 | 4.473 | Yes |

### macos-15

| Codec | Stored bytes | ms per cohort | Pareto |
| --- | --- | --- | --- |
| panvram parse | 788,530 | 21.934 |  |
| ripgrep | 1,185,817 | 6.319 | Yes |
| zstdgrep | 256,370 | 13.295 | Yes |

## Pinned competitors

| Tool | Version or commit |
| --- | --- |
| ACEAPEX | 90ebb29ca7f100802cec5ca57e5e2868d6c1aac6 |
| panvram psearch | 83a32a9b6a7fb375fa992404f59da77d9b868940 |
| zstd, zstd-seekable, zstdgrep, pzstd | 1.5.7 / f8745da6ff1ad1e7bab384bd1f9d742439278e99 |
| xz | 5.8.1 / a522a226545730551f7e7c2685fab27cf567746c |
| htslib/BGZF | 1.22.1 |
| rapidgzip | 0.16.2 |
| Kanzi C++ | 2.5.0 / d9066c662c17031233c482404930d772f209080a |
| bsc | 3.4.0 / 4d823bc57ca1ae6d39a74b244646ee545ff0dcea |
| ripgrep | 15.1.0 |

## Runner receipts

| Runner | OS / architecture | vCPUs | grep backend | 24 MiB fixture SHA-256 |
| --- | --- | --- | --- | --- |
| ubuntu-24.04 | Linux-7.0.0-1020-azure-x86_64-with-glibc2.39 | 4 | grep (GNU grep) 3.11 | 4e56a51f59dcef6111f6c649d3f00456337de532825096402f1d1548b305deb4 |
| ubuntu-24.04-arm | Linux-7.0.0-1020-azure-aarch64-with-glibc2.39 | 4 | grep (GNU grep) 3.11 | 4e56a51f59dcef6111f6c649d3f00456337de532825096402f1d1548b305deb4 |
| macos-15 | macOS-15.8.2-arm64-arm-64bit | 3 | grep (GNU grep) 3.12 | 4e56a51f59dcef6111f6c649d3f00456337de532825096402f1d1548b305deb4 |

## Run provenance

- [GitHub Actions run 48094145029](https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/48094145029)
- [Sortable HTML and raw batches](https://github.com/yasha1971-coder/hw-apex-bench/actions/runs/48094145029/artifacts/16182667241)
- Benchmark source `08814f21ea152c76adacc4cdd0e8f0843793bd98`, preregistration `b66c89f`.
- SHA-256 results.json `f9074bce82b34afb5556b90da7246850b7efc5f0f8e422e9101bdf7608af482b`.
- SHA-256 index.html `17425c1bc1c8a9b86e3581f10cc23c05c7e90effd004246f6910f8114da286fa`.
