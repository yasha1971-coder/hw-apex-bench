# HW-FAST9-2 — preregistration

Card ec0dace, 2026-12-09. Baseline FAST9-1: fast 9 vs misa77 3 is −2.7712%
in TurboBench and +0.6043% in the paired runner, a gap of 3.3755 percentage
points. Freeze before implementation or profiling.

| Main cause | Card | HW |
|---|---:|---:|
| TurboBench bypasses decoder A | 50% | 5% |
| Allocation and page backing | 30% | 75% |
| Timing loop or other work | 20% | 20% |

HW expects the actual TurboBench fast 9 path to sample the AVX2 `axw::dec_wide`
symbol. The pinned object has `-march=haswell` and the source uses runtime
AVX2 dispatch for min match 5. The previous run observed zero anonymous huge
pages in TurboBench's large allocation. Forecast for malloc versus the
2 MiB runner: −1.5 to −4.0 points in the fast 9/misa77 3 speed margin.
Forecast for the timing loop alone: within ±1 point. Compare against a fresh
reference and require at least 2 points in the observed direction to
attribute the original gap.

## Setup and gates

Same ace-core EPYC 4344P CPU0, archives and Silesia as FAST9-1. Validate the
unchanged full bytes after each sample. Profile the actual pinned TurboBench
binary on an 8 MiB Silesia prefix, with fast 9 and misa77 3 selected. Record
user-space cycle samples by symbol and the actual compile flags. This is
path evidence. Full Silesia archive timing comes from the following cases.

1. **Reference**: fixed 2 MiB backing and paired timer (250 ms warm-up and
   ≥1 s timed). Official codec object.
2. **Allocation only**: Linux malloc with the same reserve sizes and start
   offsets as TurboBench, ordinary 4 KiB pages. Same timer and codec object.
3. **Loop only**: same huge backing as reference, TurboBench-like timer:
   one checked priming decode, time first batch for ≥1 s, two further batches
   with the same iteration count, report the shortest. Use one full-file
   codec call per iteration in both timers. Compare the reported full input
   block with the pinned source's no-`-b` path.
4. **Joint**: malloc and TurboBench-like timer. This checks interaction.
5. **Path control**: compile the unchanged API with `ACEAPEX_ENV_TUNING` in
   a diagnostic build. Compare automatic wide dispatch and forced
   `ACEAPEX_FAST_DEC=scalar` using the reference allocation and timer, and
   equal objects across these two settings. The forced setting disables the
   wide A dispatch. It does not remove all AVX2 from the process.

Five alternating fast 9/misa77 3 pairs per condition. Each condition has
five misa77 A/A control pairs with the identical layout and timer. Require
each A/A pair's absolute rate ratio gap ≤0.5%. Recheck a failed A/A pair at
its original position up to three attempts, retain every attempt, and
stop that condition if the threshold cannot be met. Timing samples require
load1 <0.30 at both boundaries, the OVH-BENCH lock, verified page backing,
and byte equality. Keep all rejected attempts. No change to codec sources.

## Allocation correction before the repeat

The original malloc case stopped after its third A/A pair failed three
attempts (1.3313%, 2.3695%, 1.7843%). Disassembly showed that GCC folded the
diagnostic `malloc` plus zero fill into `calloc`. TurboBench physically
writes each byte through its volatile `vmemset`. Preserve the aborted
observations. For the joint case and a fresh allocation-only comparison,
use explicit volatile zero writes over the original three TurboBench
reserves. Use the same revised harness binary for an additional huge-page
reference. Keep five pairs, the original 0.5% gate and three attempts per
control pair. The loop-only and decoder controls retain their original
binaries. Forecasts and the 2-point attribution threshold stay fixed.
