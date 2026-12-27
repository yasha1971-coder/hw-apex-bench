# HW-APEX-214: ACEAPEX 2.14.0 comparison

**FAIL — do not switch active pins.** The fast profile passes; interactive nightly and standalone adapter regress beyond the owner’s gate. All nine cells returned exact bytes in full and region checks. No historical dated tables or existing active pins changed.

Calibration was committed locally before any measurement (`dd96fc4f07add8c83ef4401e06e7b4a84bd20770`); [calibration](CALIBRATION.md) is first on this PR. Baseline version source and candidate annotated tag are verified at the pins recorded there. 2.14.0 interactive level 12 writes header version 2 (old 2.6.5 level 2); fast 3 writes version 3 in both revisions.

Host: AMD EPYC 9V45, Linux x86_64, pinned logical CPU 2, libzstd 1.5.7, three releases compiled locally with the same compiler/flags. CPU-exclusive window coordinated by parent, `flock` + `taskset`. This is a standalone ACEAPEX-only reproduction of nightly region timer boundaries (see probe.cpp); not a full nightly execution and not a GPU result. The 24 MiB fixture SHA-256 matches the published nightly exactly; baseline fast archive sizes match the nightly. 256 identical offsets, persistent resident C99 handles, 250 ms warmup, ABBA, 5 batches × 256 reads per process. p50 and p99 medians in µs; stored bytes include embedded indexes (no required sidecars); check includes exact full decode and every offset, independently verified untimed and after each timed read.

| Profile | g KiB | old B | new B | old p50 µs | new p50 µs | old p99 µs | new p99 µs | A/A % | delta p50 % | gate | attempts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| fast | 4 | 15,191,135 | 15,191,135 | 0.842 | 0.851 | 0.942 | 0.966 | 0.12 | +1.16 | PASS | 1 |
| fast | 16 | 14,313,872 | 14,313,872 | 1.367 | 1.399 | 2.814 | 2.840 | 0.73 | +2.38 | PASS | 1 |
| fast | 64 | 13,819,328 | 13,819,328 | 3.335 | 3.396 | 6.710 | 6.785 | 0.00 | +1.81 | PASS | 1 |
| nightly-interactive | 4 | 12,522,229 | 12,525,433 | 23.222 | 28.640 | 94.386 | 104.992 | 2.78 | +23.33 | FAIL | 1 |
| nightly-interactive | 16 | 12,143,451 | 12,146,935 | 47.000 | 51.359 | 98.041 | 104.891 | 2.36 | +9.28 | FAIL | 3 |
| nightly-interactive | 64 | 12,019,727 | 12,023,403 | 82.676 | 87.225 | 131.315 | 136.224 | 0.01 | +5.50 | FAIL | 1 |
| adapter-interactive | 4 | 12,522,229 | 12,525,433 | 23.919 | 27.692 | 79.314 | 82.523 | 3.29 | +15.77 | FAIL | 1 |
| adapter-interactive | 16 | 12,143,451 | 12,146,935 | 46.932 | 50.986 | 97.225 | 105.668 | 2.98 | +8.64 | FAIL | 1 |
| adapter-interactive | 64 | 12,019,727 | 12,023,403 | 83.667 | 87.533 | 124.766 | 126.834 | 0.86 | +4.62 | FAIL | 1 |

Raw data: [host and build passport](raw/meta.json), [ordered offsets](raw/trace.txt), per-cell receipts in [raw/](raw/). All 11 attempts retained, two exceeded A/A 5% (nightly interactive g=16 KiB, A/A 5.92% and 9.17%); accepted final A/A 2.36%. No change of rule after measuring. The first untimed preparation aborted before comparing archives because `lscpu` failed in this environment; the retry used `/proc/cpuinfo` and all nine cells passed. This was not a timing attempt. All accepted interactive p50 regressions exceed 3% plus corresponding A/A. Exact counts per cell (timed run): two whole decodes and 2 × (24 MiB / g + 256) untimed region comparisons: 12,800 at g=4 KiB, 3,584 at g=16 KiB, 1,280 at g=64 KiB. Each ABBA attempt checks 4 × 5 × 256 = 5,120 timed region returns against the original (all PASS); nightly-interactive g=16 KiB checks 15,360 timed returns over three attempts. Total 56,320 timed comparisons, plus warmup checks (not counted).

Reproduction: follow `build_flags` in raw/meta.json using clean checkouts of source_refs in directories `oldfast`, `oldinteractive`, `new`. Copy neither existing archives nor sample times into a repeat run. Run `flock -x /tmp/hw214-timing.lock taskset -c <available isolated CPU> python3 benchmarks/compressed-access/hw-apex-214/run.py <dependency-dir> <new-output-dir> timing`; inspect results.json. `prepare` only performs correctness checks. The output directory must be new; retained raw files in this PR are not rewritten. Existing dated tables remain unchanged; full nightly/adapter activation and publication validation are not attempted after mandatory FAIL.

Next decision: keep active versions pending owner decision or a separately calibrated interactive performance fix. Do not treat fast-only PASS as a pass for all profiles.
