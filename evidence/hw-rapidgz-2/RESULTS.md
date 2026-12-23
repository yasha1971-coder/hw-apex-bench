# HW-RAPIDGZ-2 results

Same chr1 BGZF archive and frozen 1,000-query trace as [HW-RAPIDGZ-1](https://github.com/yasha1971-coder/hw-apex-bench/tree/e8f85eb48cd704eb37cff8ffa989dd5961c5fcdd/evidence/hw-rapidgz-1). The rapidgzip experiment addresses [issue #73](https://github.com/mxmlnkn/rapidgzip/issues/73#issuecomment-7676410837).

Original size **253,935,557 B**; BGZF archive **82,264,992 B**; original HTSlib .gzi **247,976 B**; HTSlib archive+index **82,512,968 B**. Reader versions: HTSlib 1.22.1 and rapidgzip 0.16.2.

AMD EPYC 4344P, Linux CPU 2 (single-core affinity), BGZF archive in tmpfs/RAM; Python rapidgzip seek+read versus native HTSlib. Both explicit parallelization=1 and the omitted default have one available core in this process affinity. Read size 4 KiB, primary BGZF payload block/chunk size 16 KiB, open reader and imported index per round, 250 ms warm-up, 5 ABBA cycles × 1,000 requests per round. For HTSlib its warm-up runs inside the pinned native reader. p50 is the median of per-round medians and p99 the median of per-round nearest-rank p99s, over 10 rounds per reader. A/A is the symmetric gap of the two ABBA arm medians; both readers must pass ≤3% separately per metric; both load boundaries ≤1.0.

The index import measurement is outside request time and is the median of 10 imports from the same selected clean attempt (import itself has no A/A acceptance claim). Pairs have separate matched HTSlib measurements.

## Primary comparison: every physical BGZF data-member start retained

| Mode | Effective cores | HTSlib p50 (µs) | rapidgzip p50 (µs) | HTSlib p99 (µs) | rapidgzip p99 (µs) | rapidgzip index import (µs) | rapidgzip index (B) | rapidgzip archive+index (B) | Gate | Receipt |
|---|---|---|---|---|---|---|---|---|---|---|
| pread-1 | 1 | 35.592 | 21.892 | 71.794 | 43.456 | 7737.273 | 247,992 | 82,512,984 | PASS | [raw line 1](raw.jsonl#L1) |
| pread-default | 1 | 35.627 | 21.881 | 71.845 | 43.487 | 7643.671 | 247,992 | 82,512,984 | PASS | [raw line 2](raw.jsonl#L2) |
| bytesio-1 | 1 | 35.612 | 21.511 | 71.615 | 44.138 | 7708.017 | 247,992 | 82,512,984 | PASS | [raw line 3](raw.jsonl#L3) |
| bytesio-default | 1 | 35.672 | 21.671 | 71.920 | 44.418 | 7685.017 | 247,992 | 82,512,984 | PASS | [raw line 4](raw.jsonl#L4) |

## Native index diagnostic: different checkpoint geometry

| Mode | Effective cores | HTSlib p50 (µs) | rapidgzip p50 (µs) | HTSlib p99 (µs) | rapidgzip p99 (µs) | rapidgzip index import (µs) | rapidgzip index (B) | rapidgzip archive+index (B) | Gate | Receipt |
|---|---|---|---|---|---|---|---|---|---|---|
| native-pread-1 | 1 | 35.707 | 55.224 | 71.850 | 271.320 | 52550.743 | 85,625 | 82,350,617 | PASS | [raw line 5](raw.jsonl#L5) |

## Structural index checks

There are 15,499 physical data members plus the terminal empty BGZF member. The original HTSlib GZI has 15,498 explicit entries (implicit first data member). rapidgzip 0.16.2 imports the original GZI with 15,499 points, missing the final data-member start at raw offset 253,919,232. Appending the actual terminal empty-member pair and incrementing the GZI entry count adds 16 B; the derived GZI imports 15,500 points covering all data members and EOF. The original BGZF and original GZI bytes are unchanged. The maximum raw gap is 16,384 B with the derived GZI. Native indexed_gzip/GZTOOL export after importing it failed on 0.16.2 with the window-size error recorded in [structural.json](structural.json).

| Native index chunk | Points incl. EOF | Max raw gap (B) | indexed_gzip (B) | GZTOOL (B) | indexed_gzip total (B) | GZTOOL total (B) |
|---:|---:|---:|---:|---:|---:|---:|
| 16,384 | 4,755 | 1,425,408 | 85,625 | 114,136 | 82,350,617 | 82,379,128 |
| 8,192 | 7,164 | 720,896 | 128,987 | 171,952 | 82,393,979 | 82,436,944 |

Native export/import geometry is identical in each format. Native 8 KiB and GZTOOL entries above are structural checks only; the native timing pair used the 16 KiB indexed_gzip sidecar. The earlier [16 B per-point observation](https://github.com/mxmlnkn/rapidgzip/issues/73#issuecomment-7618174119) is compatible with the 16 B GZI entries; native serialized formats cover different point counts.

Complete restoration matched the frozen source in all four primary modes and the native 16 KiB indexed_gzip mode. All completed timing rounds passed the query byte checks, including load-rejected attempts.

## Acceptance audit

| Pair | Clean attempts | Loaded attempts | Waits | Selected attempt | p50 A/A H / R (%) | p99 A/A H / R (%) |
|---|---:|---:|---:|---:|---|---|
| pread-1 | 1 | 0 | 0 | 1 | 0.154518 / 0.324401 PASS | 0.419135 / 0.112756 PASS |
| pread-default | 1 | 0 | 0 | 1 | 0.000000 / 0.182723 PASS | 1.122794 / 0.578388 PASS |
| bytesio-1 | 1 | 0 | 0 | 1 | 0.168364 / 0.374580 PASS | 0.167539 / 0.160861 PASS |
| bytesio-default | 1 | 0 | 0 | 1 | 0.056074 / 0.000000 PASS | 0.334052 / 0.854576 PASS |
| native-pread-1 | 1 | 0 | 0 | 1 | 0.084029 / 0.144760 PASS | 0.405126 / 0.055296 PASS |

Failed metrics are withheld independently without borrowing any round or metric from another attempt. The offline reducer verified every timed ABBA receipt, recomputed the admission tests and selection with exact rational arithmetic, and matched the independent selection to accepted.json.

## Registered forecasts

| Probability | Forecast | Result |
|---|---|---|
| 70% | Primary PREAD/1 p50 in 20–100 µs | HIT |
| 65% | Primary PREAD/1 p99 in 40–200 µs | HIT |
| 60% | Primary PREAD/1 p50 ≤2× matched HTSlib | HIT |
| 70% | BytesIO/1 vs PREAD/1 relative p50 difference <10% | HIT |
| 80% | Native BGZF compact index <2% of archive bytes | HIT |

## Reproduction and receipts

- [Calibration and acceptance protocol](CALIBRATION.md)
- [Structural verification](structural.json)
- [File identities](passport.json)
- [Full timing receipts](raw.jsonl)
- [Runner selection](accepted.json), [independently computed gates](gates.json), [admitted results CSV](results.csv)
- [Preparation](prepare.py), [runner](bench.py), [offline reducer](reduce.py)

`python reduce.py RUN_DIR OUTPUT_DIR` reproduces this report and the gate audit without a timing run.
