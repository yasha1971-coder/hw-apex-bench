# FAST-2 step 10 · match distance on the step 9 B parse

**Joint target HIT by the registered median and size gates.** Penalty 4 gives 42.47428% and 12,172.93 MB/s against misa77 3 at 12,149.91 MB/s. The speed margin is +0.19% and the A/A spread is 0.18%. Penalty 4 leads in three of five same-round comparisons. Its gain over B is +2.15%.

| Point | Stored % | Median D MB/s | Five-round range MB/s | D vs. misa77 3 |
|---|---:|---:|---:|---:|
| B (0) | 41.59007 | 11,916.38 | 11,834.64–11,932.80 | −1.92% |
| Penalty 1 | 41.62645 | 11,898.97 | 11,886.64–11,924.36 | −2.07% |
| Penalty 2 | 41.80554 | 11,993.13 | 11,930.74–12,007.55 | −1.29% |
| Penalty 4 | 42.47428 | 12,172.93 | 12,139.79–12,186.93 | +0.19% |
| Penalty 8 | 43.84103 | 12,247.58 | 12,209.00–12,285.92 | +0.80% |
| misa77 3 | 42.59564 | 12,149.91 | 12,112.58–12,160.90 | 0.00% |

## Archives and locality

The score adds the specified cost once for a distance greater than 32 KiB and twice for a distance greater than 256 KiB. Costs are expressed in quarter-byte score units. The parser retains the step 9 match probe budget and considers the longest available match in each distance tier. Every timed ACEAPEX archive is v3 and uses the exact step 9 decoder A binary. The penalty-zero archive is byte-identical to B.

| Penalty units per tier | Archive bytes | Stored % | Tokens at ≤32 KiB | Tokens at >32–256 KiB | Tokens at >256 KiB |
|---:|---:|---:|---:|---:|---:|
| 0 (B) | 88,149,115 | 41.59007 | 50.65% | 32.52% | 16.83% |
| 1 | 88,226,237 | 41.62645 | 57.19% | 29.21% | 13.60% |
| 2 | 88,605,804 | 41.80554 | 58.80% | 29.06% | 12.14% |
| 4 | 90,023,179 | 42.47428 | 65.23% | 26.46% | 8.31% |
| 8 | 92,919,982 | 43.84103 | 79.64% | 17.06% | 3.29% |

The size ceiling is 90,289,643 B. The corpus is 211,947,520-byte Silesia (`a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2`). The archived reference is the same misa77 3 as step 9. Both v3 decoders independently restored every candidate byte for byte. The archive and reused binary SHA-256 values were checked before the run. [Preregistration](CALIBRATION.md) · [Distance counts](candidates.json) · [Archive hashes](archives.sha256) · [Build hashes](build.sha256) · [Round trips](roundtrip.tsv)

## Timing and PMU

| Point | Cycles/token · /B | Instructions/token · /B | Branch mispredictions/token · /B |
|---|---:|---:|---:|
| B (0) | 8.2510 · 0.44617 | 30.0722 · 1.62614 | 0.024874 · 0.001345 |
| Penalty 1 | 8.3014 · 0.44653 | 30.1527 · 1.62190 | 0.025361 · 0.001364 |
| Penalty 2 | 8.4010 · 0.44431 | 30.2576 · 1.60026 | 0.026971 · 0.001426 |
| Penalty 4 | 8.5911 · 0.43685 | 30.4909 · 1.55044 | 0.030742 · 0.001563 |
| Penalty 8 | 8.7101 · 0.43422 | 30.8236 · 1.53665 | 0.037170 · 0.001853 |
| misa77 3 | 7.1626 · 0.43944 | 19.4354 · 1.19240 | 0.042936 · 0.002634 |

| Point | Loads/token · /B | Stores/token · /B | L1D demand fills/token · /B | L2 data misses/token · /B |
|---|---:|---:|---:|---:|
| B (0) | 3.4582 · 0.18700 | 2.3146 · 0.12516 | 0.76897 · 0.04158 | 0.015894 · 0.0008595 |
| Penalty 1 | 3.4738 · 0.18686 | 2.3286 · 0.12526 | 0.72649 · 0.03908 | 0.013915 · 0.0007485 |
| Penalty 2 | 3.5049 · 0.18537 | 2.3519 · 0.12439 | 0.71085 · 0.03760 | 0.013016 · 0.0006884 |
| Penalty 4 | 3.5830 · 0.18220 | 2.4043 · 0.12226 | 0.64334 · 0.03271 | 0.011022 · 0.0005605 |
| Penalty 8 | 3.6987 · 0.18439 | 2.4729 · 0.12328 | 0.47544 · 0.02370 | 0.006921 · 0.0003450 |
| misa77 3 | 4.6783 · 0.28702 | 2.3318 · 0.14306 | 0.44607 · 0.02737 | 0.004017 · 0.0002464 |

Penalty 4 lowers demand L1D fills per byte by 21.3% and L2 data misses per byte by 34.8% from B. Its remaining ratios to misa77 3 are 1.20× and 2.27×. The joint size/speed forecast and the two cache thresholds are HIT. The +2.15% speed gain from B is in the forecast +1–4% interval. Penalty 4 also stays under 0.17 stores/B.

| Point | Retiring | Bad speculation | Frontend bound | Backend bound |
|---|---:|---:|---:|---:|
| B (0) | 53.77% | 3.42% | 3.90% | 38.91% |
| Penalty 1 | 53.51% | 3.42% | 3.94% | 39.14% |
| Penalty 2 | 53.31% | 3.55% | 3.98% | 39.20% |
| Penalty 4 | 52.34% | 3.96% | 4.33% | 39.36% |
| Penalty 8 | 52.03% | 4.59% | 4.91% | 38.34% |
| misa77 3 | 42.08% | 5.92% | 11.41% | 40.56% |

EPYC 4344P CPU0, 1 thread, OVH-BENCH, load1 below 0.30 at both boundaries, ≥250 ms warm-up, ≥1 s timed loop, and fully backed 2 MiB input and output pages. Five alternating A/A pairs, five alternating speed rounds, three observations per grouped counter set with 100% event coverage. Each sample is normalized by its own timed iteration count multiplied by token count or output length. L1D counts demand fills. L2 counts core data requests missing L2, excluding L2 prefetch requests. [Raw observations](measurements.jsonl) · [Buffer backing](buffer-pages.tsv)

The log has 94 accepted observations, 76 load-rejected attempts and two preflight waits. The runner paused during TB-RANK-1 and resumed from the same journal after the SSH session ended, with no reruns of admitted observations. The gates use unrounded sizes and medians. The median of the five paired penalty-4/misa77 ratios is 1.001237.

Recompute the table with `python3 evidence/fast2-step10/summarize.py evidence/fast2-step10`.
