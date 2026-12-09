# FAST-2 step 7 · v4 fixed commands and split streams

**Joint target MISS.** The best size-eligible point is v4 byte optimum, at 89,687,156 bytes, 42.31574% of Silesia, and 8,508.37 MB/s. Same-run misa77 3 delivered 12,166.33 MB/s, a relative gap of -30.07% for v4. The 42.60% ceiling is 90,289,643 bytes.

| Point | Archive bytes | Stored % | Median D MB/s | Instructions/token | Instructions/B | Cycles/B | Branch misses/token |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fast 8 stock | 83,113,789 | 39.21432 | 9,589.39 | 44.52 | 1.971 | 0.550 | 0.1315 |
| Fast 8 cap-only | 89,702,188 | 42.32283 | 10,842.65 | 40.16 | 2.104 | 0.486 | 0.0213 |
| Fast 8 cap + merge | 96,878,042 | 45.70850 | 11,555.76 | 40.18 | 1.889 | 0.457 | 0.0231 |
| Fast 8 byte optimum | 86,220,889 | 40.68030 | 10,096.24 | 39.65 | 2.419 | 0.520 | 0.0088 |
| Fast 8 branch-priced optimum | 86,221,216 | 40.68046 | 10,133.05 | 39.65 | 2.419 | 0.519 | 0.0088 |
| v4 cap-only | 93,781,644 | 44.24758 | 8,900.94 | 28.11 | 1.473 | 0.592 | 0.1131 |
| v4 byte optimum | 89,687,156 | 42.31574 | 8,508.37 | 27.63 | 1.686 | 0.618 | 0.0775 |
| v4 branch-priced optimum | 89,686,078 | 42.31523 | 8,474.15 | 27.63 | 1.686 | 0.619 | 0.0774 |
| misa77 3 | 90,280,397 | 42.59564 | 12,166.33 | 19.44 | 1.192 | 0.437 | 0.0428 |

## Forecast vs. fact

- Size gate HIT. The expected 40.6–42.0% interval missed. The v4 cap-only archive is 44.24758%.
- Instructions/token forecast MISS, with 27.63 at the best size-eligible point. The separate target of at most 20 missed.
- The ≥10% same-parse speed forecast missed. The matching v3 parse gives 10,096.24 MB/s, so v4 changes D by -15.73%.

On the same byte-optimal parse, v4 issues 27.63 instructions/token versus 39.65 for v3, and needs 0.618 cycles/B versus 0.520. Branch misses increase from 0.0088 to 0.0775/token. The v4 command and literal lengths also imply 834,565,565 logical output-store bytes for 211,947,520 decoded bytes (3.94×) from the fixed-width copies. That store count is derived from the archive and code at the decoder boundary. Cache and DRAM traffic were outside this counter set.

## Arbiter

The v4 transcodes preserve each literal run, match length and block-local absolute source from step 6. All nine archives restore the pinned Silesia input byte for byte. The fixtures cover literal escapes, short and full 32-byte matches, and archive boundaries. All 57 positive fixtures passed and five negative controls were rejected. A v4 run validates the immutable archive layout when opening it before the timed loop. Other rows reuse the stock benchmark entry points. The prepared output and input archive buffers have the same full huge-page backing policy across every row.

Ace-core, CPU0, 1 thread, OVH-BENCH, five alternating repeats, ≥250 ms warm-up, ≥1 s timed loops, RAM destination. A/A medians 9,533.35 and 9,541.35 MB/s, 0.0839% spread. 64 clean observations and 24 loaded attempts. Perf uses all four events over the timed decode loop at 100% coverage. The Silesia SHA-256, geometry, preflight and protocol are pinned in [prepare.sh](prepare.sh) and [CALIBRATION.md](CALIBRATION.md).

```sh
bash evidence/fast2-step7/prepare.sh "$step0" "$misa_source" "$step3" "$step4" "$step6" "$silesia" "$step7"
FAST2_PAGE_LOG="$step7/buffer-pages.tsv" python3 evidence/fast2-step7/run_v4.py all \
  "$step7/bench" "$silesia" "$step7/archives" "$step7/measurements.jsonl"
```
