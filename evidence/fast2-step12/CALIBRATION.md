# FAST-2 step 12 — preregistration

Card HW-FAST2-12 at yasha-context dbaf801 on 2026-12-09. Freeze before decoder
code. Start by profiling decoder A on the frozen penalty-4 archive. The
step-9 source and compiled decoder A already contain four direct tokens per
back edge, with stream bounds hoisted into a batch limit. The new experiment
moves the individual token length and match-source eligibility checks into
one preflight per group. Compare two- and four-token groups with decoder A.
The checked token path handles short ends and groups that fail preflight.
Keep the archive format, fixed vector copy widths and input hashes unchanged.

## Forecast and gates

| Forecast | Card | HW |
|---|---:|---:|
| Group 4 instructions/token ≤25 | expected | 45% |
| Group 4 D gain vs A +3% to +6% | expected | HW central range −2% to +3% |
| Group 4 D ≥1.03 × same-run misa77 3 at ≤42.60% | 40% | 25% |

The prior loop already shares the back edge. A group preflight may save
retired instructions, but data preparation or failed preflights may absorb
the savings. Reject group 4 if its median D gain over A is below +1.5%.
Judge the main target by the same-run median D and exact archive sizes.
Record both variants regardless of the outcome.

## Method

Use the 211,947,520-byte Silesia
(a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2) and the
90,023,179-byte penalty-4 archive
(73c6199681448ff4332880e7a904531a1448776bcc14589eb400732d78895df2).
Keep misa77 3 and decoder A from the frozen step-9 benchmark (1b48e2d8).
Use the same benchmark harness, flags, one thread, ace-core CPU0, OVH-BENCH,
load1 <0.30 at both boundaries, identical full 2 MiB backing policy,
≥250 ms warm-up, ≥1 s timed. Verify exact recovery for Silesia and legitimate
short-tail fixtures whose ends fall at each position within a group.

Measure instructions for decoder A first, using perf sampling at decode
time and the exact compiled loop. Attribute sampled sites or hot-path
instructions separately to bounds/eligibility, loop state and payload
work. Report sampling limitations and give a separately labelled estimate
from disassembly if events cannot separate individual instructions. Refresh
normalized PMU counters for baseline and candidates during the comparison.

Time fifteen rounds with one observation per point per round (A / group 2 /
group 4 / misa77 3). Alternate the order in successive rounds. Compare
each candidate with the misa77 observation in its own round. A/A on the
frozen harness with 15 matched misa77 pairs before and after the comparison
must pass the step-11 signed-median-ratio gap of at most 0.5% in each control.
Record individual paired variation and keep failed load attempts in the raw
journal. Time only after controls pass. Keep the prototype in this benchmark
branch. No production changes.
