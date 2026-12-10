# HW-DENSE-2 on Silesia

The unchanged-wire table decoder missed the continuation gate of 6,000 MB/s.

| Decoder | Archive, B | Archive / input | Median D, MB/s |
|---|---:|---:|---:|
| misa77 6 | 68,541,226 | 32.33877% | 10,211.20 |
| dense-1 w4-p0 | 67,675,316 | 31.93022% | 3,433.41 |
| dense-2 same wire | 67,675,316 | 31.93022% | 3,304.89 |

Dense-2 is 3.74% slower than the paired dense-1 baseline and reaches
0.324× misa77 6 D, at 865,910 B fewer than its archive. A new wire command
byte was unnecessary for the table experiment. The speed gate ended the
series before the 15-pair confirmation.

Five alternating screening rounds ran on CPU0 of the EPYC 4344P under
OVH-BENCH. The misa77 6 A/A gaps were 0.0860% before and 0.3964% after,
both below 0.5%. All 41 CLEAN observations, including diagnostics and
controls, restored Silesia byte for byte with full 2 MiB page coverage
on the archive and output buffers. The timed speed intervals ran for
at least 1 s after a 250 ms warm-up and had load1 below 0.30 at both
boundaries. The journal retains all 25 rejected LOADED observations.
The release and ASan/UBSan checks passed. [Exact results](result.json) ·
[Edges](edges.txt) · [Hashes](artifacts.sha256) · [Toolchain](toolchain.txt)

## Baseline profile before decoder changes

The unchanged dense-1 w4-p0 archive has 15,328,494 commands, or 74.06 per
KiB. The misa77 6 figures per token use the existing census of approximately
63.9 tokens/KiB from the task. Figures per decoded byte use the exact common
Silesia length. [Raw PMU groups](observations.jsonl)

| Metric | Dense-1 / command | misa77 6 / token | Dense-1 / decoded B | misa77 6 / decoded B |
|---|---:|---:|---:|---:|
| Cycles | 21.12 | 8.25 | 1.528 | 0.515 |
| Retired instructions | 63.42 | 22.10 | 4.586 | 1.379 |
| Retired branches | 10.81 | 1.83 | 0.782 | 0.114 |
| Retired branch misses | 0.3010 | 0.0248 | 0.02177 | 0.00155 |
| Load dispatches | 23.86 | 5.96 | 1.726 | 0.372 |
| Store dispatches | 7.68 | 2.27 | 0.556 | 0.142 |
| Demand L1D fills | 0.843 | 0.842 | 0.06095 | 0.05254 |
| Requests missing L2 | 0.240 | 0.100 | 0.01739 | 0.00626 |

| Zen 4 dispatch slots | Dense-1 share | misa77 6 share | Dense-1 slots/B | misa77 6 slots/B |
|---|---:|---:|---:|---:|
| Retiring | 46.12% | 41.93% | 4.229 | 1.294 |
| Bad speculation | 14.86% | 3.98% | 1.363 | 0.123 |
| Frontend bound | 21.75% | 4.86% | 1.994 | 0.150 |
| Backend bound | 17.26% | 49.22% | 1.583 | 1.519 |

One accepted capture per group and decoder has 100% event coverage.
Top-down uses `6 × r76` for
total slots, `rc1` for retired ops, `r7aa − rc1` for bad speculation, and
`r1000001a0` / `r100001ea0` for frontend / backend. Load and store dispatches
are the named PMU counters without combined load-store dispatches. The
benchmark uses decode-only counter enablement. [FAST-2 top-down method](https://github.com/yasha1971-coder/hw-apex-bench/blob/codex/fast2-step8/evidence/fast2-step8/RESULTS.md)

| Baseline path | Commands | Share of commands | Share of sampled cycles |
|---|---:|---:|---:|
| Direct path | 12,787,503 | 83.42% | 63.50% |
| Checked path in total | 2,540,991 | 16.58% | 15.53% |
| Of which escape body | 1,407,068 | 9.18% | 2.50% |
| Group control, common helpers and other lines | | | 20.97% |

The escape extension adds 2,814,136 B, or 4.16% of w4-p0's archive. Escape
body samples cover descriptor validation and advancement on lines specific
to escapes. Shared checked work and branch recovery are outside that 2.50%
attribution. The `cycles:u` capture returned 3,562 user-space samples. Perf
warned that kernel relocation symbols were unavailable. The user-mode
source mapping uses the exact profiled ELF. [Exact path trace](trace.json) ·
[Samples](path-samples.txt) · [Source attribution](path-cycles.json)

## Candidate

The original format already indexes a 256-entry table and reads a masked
32-bit word for explicit distances. The candidate keeps that wire and uses
a conditional move for repeats, batches stream bounds by groups of four,
uses a single per-command distance bound and calls the checked path for
escapes and exceptions. The compiler emitted one 16-byte vector literal
store and one 32-byte vector match store for each short command. Near-tail
commands and malformed input retain the original bounds checks.

## Forecast versus result

The direct path handles 83.42% of commands and branch misses per command
are higher than misa77 6, as forecast. The measured same-wire speed factor
of 0.963× misses both the HW forecast (1.35–1.85×) and the coordinator
forecast (1.8–2.4×). The ≥6,000 MB/s gate and the joint comparison with
misa77 6 both missed. The new-wire forecast had no trial.

The profile places 63.50% of sampled cycles on the original direct source
lines and just 2.50% on explicit escape processing. Even removing all
sampled checked-path work, a 15.53% share, would reach only about 4,064
MB/s by Amdahl's law if the rest of the decoder were unchanged. The major
gap is instructions and data dispatches per decoded byte, with additional
frontend and speculation loss. Any further format trial needs a new
case for reducing the hot-path work per decoded byte while retaining the
measured density.
