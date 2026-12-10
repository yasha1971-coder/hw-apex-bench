# HW-KANZI8-1 — preregistration

Card `8f53b66`, 2026-12-10 UTC. One thread on ace-core CPU0, Silesia
reference tar 211,947,520 B, SHA-256
`a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2`.
Use TurboBench `70106b90bc7c6ad4932af3979f04edf6b3ab5075`, the
HW-FAST9-1 static build recipe, Kanzi 2.6.0, and a pinned ACEAPEX dev
with CM v2 and the BWT profile. Test the whole file and the ordered 26
independent chunks (25 × 8 MiB and the trailing 2,232,320 B). The
chunked result includes the actual codec archive bytes. Report any
outer TurboBench framing separately. Measure r66 separately if its
pinned checkout has a one-command build and a usable round trip.

| Hypothesis | Card | HW |
|---|---:|---:|
| Model v3 r66 stores fewer bytes than Kanzi 8 on the 26 chunks | 95% | 90% |
| Model v3 r66 reaches ≥1.2× Kanzi 8 D on the 26 chunks | 45% | 35% |
| ACEAPEX level 22 stores fewer bytes than Kanzi 8 | 30% | 25% |

Prior r66 results are against Kanzi 9, whose D baseline differs from
Kanzi 8. HW expects chunked r66 at 1.05–1.19× Kanzi 8 D. Check actual
size and D jointly, with strict `<` for bytes and `≥1.2×` for D, before
rounding. On a D miss report the factor `1.2 / observed_speed_ratio`.

Keep the same flags and input for A/A against Kanzi 8 in each TurboBench
mode. Require ≤1% between accepted passes and a full byte comparison
for every archive. All timing and heavyweight builds use OVH-BENCH.
Record compiler, exact source pins, framing, and load receipts.

## A/A series boundary amendment before the next pair

On the chunked input the first three-minute A was CLEAN at end load1
1.00. Two short B trials were LOADED at end load1 1.40 and 1.03. Both
had empty foreign-process lists at start and end. Keep those runs and
their original decisions. Run the next whole A/A pair back-to-back
under one OVH-BENCH lock as one series. Each invocation still does
its own full byte check and writes its own TBB. Record load at the
outer boundaries and between the two invocations. Apply the existing
duration rule to the series: for over five minutes require start
load1 <0.30 and no foreign process above 10% CPU at the two outer
boundaries. For five minutes or less keep the end load1 ≤1.0 gate.
The A/A threshold remains ≤1%; forecasts and the comparison points
stay fixed. The previous standalone A is retained outside the new pair.

## Separate CLI control correction before the Kanzi retry

The first CLI comparison produced identical Kanzi 8/9 sizes and
approximately 350 MB/s D for each. The Kanzi parser ignored the
attached shorthand `-l8`, `-l9` and `-j1`. Reject both baseline rows
and their A/A. Use `--level=8` / `--level=9`, `--jobs=1` and inspect
every archive header for TPAQ or TPAQX before timing. Retake CLI A/A
and the Kanzi rows under OVH-BENCH. The original pinned r66
command, its three byte-exact decode passes, and the long-series
load receipt are valid. Keep that r66 row and the original JSON,
with the latter linked by SHA-256. TurboBench and the forecasts
remain unchanged.
