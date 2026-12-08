# FAST-2 step 1 — stock decoders

**Outcome.** No tested fast level meets both the archive-size and decode-rate
conditions against misa77 3, 5, or 6. Relative to misa77 3, the preregistered
candidate fast 7 is 1.883% smaller and 11.596% slower. It needs a 13.117% speed
gain at its current archive size to match same-run misa77 3.

## Silesia ladder and Pareto set

| Codec | Level | Bytes | Size | Median D (MB/s) | D range (MB/s) | Pareto |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| ACEAPEX fast | 4 | 86,234,053 | 40.687% | 7,464.36 | 7,447.81–7,498.24 | |
| ACEAPEX fast | 5 | 117,347,683 | 55.366% | 12,030.93 | 12,014.78–12,536.35 | Yes |
| ACEAPEX fast | 6 | 103,552,607 | 48.858% | 10,676.03 | 10,648.66–11,317.98 | Yes |
| ACEAPEX fast | 7 | 88,580,614 | 41.794% | 9,153.19 | 8,790.65–9,575.56 | |
| ACEAPEX fast | 8 | 83,113,789 | 39.214% | 8,347.83 | 8,308.97–8,417.36 | |
| misa77 | 3 | 90,280,397 | 42.596% | 10,353.77 | 10,277.11–10,387.34 | Yes |
| misa77 | 5 | 80,028,646 | 37.759% | 9,186.59 | 9,173.82–9,967.01 | Yes |
| misa77 | 6 | 68,541,226 | 32.339% | 8,699.39 | 8,689.65–8,715.38 | Yes |

| Reference | Fast levels with bytes ≤ reference | Fast levels with D ≥ reference | Both |
| --- | --- | --- | --- |
| misa77 3 | 4, 7, 8 | 5, 6 | None |
| misa77 5 | None | 5, 6 | None |
| misa77 6 | None | 5, 6, 7 | None |

The median Pareto set is misa77 6 → misa77 5 → misa77 3 → fast 6 → fast 5,
ordered by size. Misa77 5 excludes fast 7 from this exact median set by
0.364% in D relative to misa77 5. That gap is smaller than the 1.105% A/A
difference and the speed ranges overlap. Fast 7's size excess over misa77 5
is 10.686% and independently rules out coverage of that reference.

A/A lane medians were 9,104.24 and 9,205.42 MB/s, with a 1.1052% symmetric
difference (2% gate). All 10 A/A and 40 speed observations used identical
decoded bytes. Load1 was at most 0.29 on accepted boundaries. Four A/A and
17 speed attempts exceeded the load cap. Two A/A attempts waited at lock
acquisition without timing.

Fast 7 was the closest measured point by the preregistered margin. Its
speed of 0.8840× misa77 3 falls inside the forecast 0.78–0.99× interval.

## Fast 7 Zen 4 top-down

| Category | Share of dispatch slots |
| --- | ---: |
| Retiring | 39.90% |
| Backend bound | **35.68%** |
| ↳ Memory estimate | 27.15% |
| ↳ Other backend | 8.54% |
| Bad speculation | 13.90% |
| Frontend bound | 10.49% |

Retiring, backend, bad speculation, and frontend add up to 99.978% in the
same-window group at 100% counter coverage. An independent dispatch group
measured 0.006% SMT contention. The initial separate groups accounted for
97.216%. Their different decode rates prompted the simultaneous check.
The simultaneous group uses five events with the NMI watchdog enabled.

Backend is the largest non-retiring bucket, as forecast. The decode requires
0.578 core cycles per output byte in the combined sample. In the separate
backend detail sample, the oldest operation had yet to execute with no
retirement on 57.29% of cycles, including 43.58% of all cycles where the
oldest operation awaited load data. That ratio assigns about 76.08% of the
backend slot estimate to memory. It covers load latency throughout the
memory hierarchy. The report retains all four admitted profiles and the
load-rejected observations in the raw log.

## Method

- Preregistration `b3f44fc`. ACEAPEX dev `90ebb29ca7f100802cec5ca57e5e2868d6c1aac6`
  and misa77 0.9.0 `8d437fe4222ea83d3cccfd14067d209139ceb679`. Both stock one-thread
  decode APIs use the original native driver from step 0. The driver build
  with the corrected perf handshake is used for both speed and counters.
- Silesia reference tar, 211,947,520 bytes, SHA-256
  `a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2`.
  Six archive hashes were matched against step 0. Fast 5 and 6 were generated
  by the pinned encoder and passed full byte checks. The size metric is
  the complete archive on disk.
- EPYC 4344P (ace-core), CPU0, one thread, full pre-touched output in RAM,
  ≥250 ms warm-up and ≥1 s timed decode per observation. Full reconstruction
  is compared with the same source before and after the timed loop. The
  OVH-BENCH lock and load1 below 0.30 at both boundaries govern admission.
  The raw log includes rejected observations and `CLEAN` is the analysis set.
- Speed is a median of five observations in alternating codec order as far
  as the five-versus-three ladder allows. Round start and within-codec
  order rotate, with reverse order on alternate rounds. A/A compares five
  fast 7 self-pairs before the speed sweep.
- Profiling counts only the warm decode loop. Zen 4 top-down has six dispatch
  slots per unhalted core cycle. The final level-1 figures share a counter
  window. The detailed backend and SMT groups use their respective one-second
  observations. The backend memory estimate multiplies the backend slot
  fraction by the ratio of no-retire cycles waiting on load data to cycles
  waiting for the oldest operation to execute. The memory category spans
  load delays at multiple levels of the memory hierarchy.
  [Linux perf Zen 4 pipeline metrics](https://raw.githubusercontent.com/torvalds/linux/v6.6/tools/perf/pmu-events/arch/x86/amdzen4/pipeline.json)
  [Zen 4 core events](https://raw.githubusercontent.com/torvalds/linux/v6.6/tools/perf/pmu-events/arch/x86/amdzen4/core.json)
  [Zen 4 dispatch events](https://raw.githubusercontent.com/torvalds/linux/v6.6/tools/perf/pmu-events/arch/x86/amdzen4/other.json)

## Reproduction

Using the step 0 scratch directory and an isolated step 1 scratch directory:

```sh
bash prepare.sh "$step0" "$step1" "$silesia"
python3 runner.py all "$step0/fast2-perf" "$silesia" "$step1/archives" "$step1/measurements.jsonl"
```

The runner imports the step 0 lock, load gate, and timed-loop wrapper from
the adjacent evidence directory. `PYTHONPATH="$step0"` also works when
running from a copy of `runner.py` in the scratch directory with the step 0
`run.py` at that path. Keep the same log to resume at the missing observation.
