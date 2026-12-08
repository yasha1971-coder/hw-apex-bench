# FAST-2 step 2 — fast 7 decoder changes

**Outcome.** Reject A and B at the +3% gate. A+B also misses the gate and
same-run misa77 3. The fast 7 archive stays at 41.79365%. The best median
is still the unchanged stock decode.

The fast 7 row for a future TurboBench PR is gated on reaching same-run
misa77 3 decode throughput.

## Decode speed

| Configuration | Median D (MB/s) | D range (MB/s) | Change vs stock | Change vs control |
| --- | ---: | ---: | ---: | ---: |
| Fast 7 stock | 9,297.08 | 9,195.22–9,658.08 | — | — |
| Prototype control | 9,255.86 | 9,235.97–9,758.76 | −0.44% | — |
| A (masked copies) | 8,976.83 | 8,957.97–9,742.82 | −3.44% | −3.01% |
| B (match-source prefetch) | 6,104.54 | 5,996.83–6,123.75 | −34.34% | −34.05% |
| A+B | 5,884.37 | 5,623.14–6,050.23 | −36.71% | −36.43% |
| misa77 3 | 11,318.86 | 10,388.63–11,374.35 | | |

The A/A lane medians were 9,266.669 and 9,235.547 MB/s, a 0.3364%
relative difference against the 2% gate. Ten A/A and 30 speed
observations passed the byte and load checks. Twelve speed attempts were
rejected on load. The extraction control lies within 0.45% of stock by
median, and the variants miss the acceptance gate against both baselines.

This run's stock fast 7 needs +21.75% to match its misa77 3 median. The
misa77 3 range shifted upwards relative to step 1. The slowest same-run
misa77 3 observation still outran the fastest fast 7 observation from
stock or any prototype. The results compare the medians from step 2.

## Top-down and load waits

| Configuration | Retiring | Bad speculation | Frontend | Backend | Memory estimate | Cycles/byte | Load-wait cycles/byte |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fast 7 stock | 40.48% | 13.76% | 10.62% | 35.14% | 26.74% | 0.570 | 0.222 |
| Prototype control | 43.60% | 14.24% | 11.65% | 30.50% | 23.01% | 0.541 | 0.248 |
| A | 41.02% | 5.98% | 6.00% | 46.99% | 37.92% | 0.587 | 0.251 |
| B | 61.73% | 8.68% | 6.77% | 22.80% | 17.40% | 0.883 | 0.220 |
| A+B | 62.78% | 5.14% | 3.92% | 28.15% | 20.24% | 0.895 | 0.215 |
| misa77 3 | 39.37% | 5.44% | 10.66% | 44.52% | 38.56% | 0.468 | 0.265 |

The four top-down categories are simultaneous dispatch-slot shares. Memory
is nested in backend and estimated using the independent load-wait sample.
Both groups had 100% event coverage for every configuration. The slot
accounting is 99.983%–99.996%. Five profiles were rejected on load, and
the maximum accepted load1 across the experiment was 0.29.

- A reduced bad speculation by 7.77 percentage points versus stock, meeting
  the counter prediction. Dispatched ops that failed to retire fell from
  0.470 to 0.211 per byte. Backend rose to 46.99% of slots. The measured
  throughput missed the +3% gate.
- B reduced the share of load-wait cycles from 40.48% to 25.08%. Its
  load-wait cost per byte was almost unchanged against stock and 11.3%
  lower against the extraction control. Retired macro-ops rose to 3.271
  per byte from 1.384 stock and 1.416 control. Total cycles per byte rose
  to 0.883. The extra work outweighs the measured change in load waits.
- A+B recorded the lowest share of bad speculation and the highest total
  cycles per byte among the fast 7 configurations. The same-run speed
  target remained unmet.

## Method

- The forecast and gates were committed first as `e434d50`. ACEAPEX dev
  `90ebb29ca7f100802cec5ca57e5e2868d6c1aac6` and misa77 0.9.0
  `8d437fe4222ea83d3cccfd14067d209139ceb679` are the pins from step 1.
- The silesia reference tar is 211,947,520 bytes. The unchanged complete
  fast 7 archive is 88,580,614 bytes (41.79365%). The misa77 3 archive is
  90,280,397 bytes (42.59564%). Their SHA-256 values match step 1. All six
  configurations rendered the exact source in the untimed check with the
  destination bytes initialized to the complement of the source.
- A replaces short-token copy-size branches with BMI2-generated masks and
  AVX-512BW exact-byte loads and stores. It retains escape and bounds checks
  and a rare match tail branch. B places one `prefetcht0` ahead of the same
  block's current copy. It uses the exact source address two direct tokens
  ahead when the intervening length is known and falls back to one token
  ahead when possible. It skips hints near the end of a guarded run when the
  next source cannot be checked. The control uses the extracted prototype
  with both switches disabled. The stock path uses the ordinary library API.
- All timed observations use ace-core (EPYC 4344P), CPU0, one thread and
  pre-touched full output in RAM. The OVH-BENCH lock is held during each
  observation. Each accepted observation has load1 below 0.30 at both
  boundaries, ≥250 ms warm-up and ≥1 s timed decode. Output bytes are
  compared before and after timing. A/A uses five alternating stock
  self-pairs. Each speed is a median of five rotated/reversed observations.
- Each row has a simultaneous Zen 4 level-1 slot profile and a separate
  backend no-retire profile. The memory slot estimate multiplies the backend
  share by the fraction of no-retire cycles with the oldest unfinished
  operation waiting on load data. The raw cycles fraction uses unhalted
  core cycles as its denominator. Counters exclude warm-up and byte checks.
  [Linux perf Zen 4 formulas](https://raw.githubusercontent.com/torvalds/linux/v6.6/tools/perf/pmu-events/arch/x86/amdzen4/pipeline.json)
  [Zen 4 core event definitions](https://raw.githubusercontent.com/torvalds/linux/v6.6/tools/perf/pmu-events/arch/x86/amdzen4/core.json)

## Reproduction

Use the step 0 build directory and the step 1 archive directory with the pins
above. From this evidence directory:

```sh
bash build.sh "$step0" "$misa_source" "$step1" "$step2"
python3 run_fast7.py all "$step2/bench" "$silesia" "$step1/archives" "$step2/measurements.jsonl"
```

The runner uses the existing step 1 and step 0 helpers. With scratch copies,
set `PYTHONPATH="$step1:$step0"` so that it can import their Python files.
Accepted observations in the same log are reused when resuming.
