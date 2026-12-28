# HW-APEX-214 repeat: trailer-small-blocks f4045b4

**PASS 9/9 under the original 3% + A/A gate; candidate is not an active pin.** Compare against 2.7.1 fast (both), 2.6.5 writer / 2.7.1 reader nightly interactive and 2.6.5 standalone interactive. The candidate is the exact branch commit `f4045b4f1dea6befdcd09b8a841ae06d1349a5b0`, CLI identifies 2.14.0-dev. This is the original standalone resident C99 benchmark, not a full nightly, release, GPU or general workload verdict.

[Preregistration](CALIBRATION.md) committed locally `e1c1bdb637eaa006b18b09023ccd51408be8b419`, remotely `24d500a55c00b7ad64fd284b46ff35c9e32dcd6e` before timing. Same EPYC 9V45 model, new VM, one pinned logical CPU 2, GCC 14.2.0, libzstd 1.5.7. Same [fixture and trace hashes](raw/meta.json), 256 identical 4 KiB reads, g=4/16/64 KiB, C99 persistent resident handle, one writer thread, 250 ms warmup, ABBA, 5 batches of 256. Same `../run.py` and `../probe.cpp` unchanged. All baseline archives match original run hashes. Stored B includes embedded index and trailer.

| Profile | g KiB | Old B | Candidate B | Old p50 µs | Candidate p50 µs | Old p99 µs | Candidate p99 µs | A/A % | p50 delta % | Gate | Attempts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| fast | 4 | 15191135 | 15191135 | 0.847 | 0.842 | 0.997 | 0.972 | 1.06 | -0.59 | PASS | 1 |
| fast | 16 | 14313872 | 14313872 | 1.375 | 1.362 | 2.845 | 2.804 | 1.09 | -0.91 | PASS | 1 |
| fast | 64 | 13819328 | 13819328 | 3.355 | 3.350 | 6.690 | 6.695 | 0.00 | -0.15 | PASS | 1 |
| nightly-interactive | 4 | 12522229 | 12574609 | 22.654 | 23.455 | 75.342 | 75.864 | 4.47 | 3.54 | PASS | 1 |
| nightly-interactive | 16 | 12143451 | 12159247 | 45.541 | 47.198 | 96.469 | 99.258 | 3.46 | 3.64 | PASS | 1 |
| nightly-interactive | 64 | 12019727 | 12026499 | 82.989 | 84.156 | 118.532 | 120.150 | 0.05 | 1.41 | PASS | 1 |
| adapter-interactive | 4 | 12522229 | 12574609 | 22.891 | 23.217 | 73.660 | 77.691 | 1.25 | 1.42 | PASS | 1 |
| adapter-interactive | 16 | 12143451 | 12159247 | 48.657 | 46.583 | 96.274 | 99.903 | 2.47 | -4.26 | PASS | 2 |
| adapter-interactive | 64 | 12019727 | 12026499 | 83.545 | 83.910 | 118.987 | 119.899 | 0.35 | 0.44 | PASS | 1 |

10 ABBA attempts; one mechanically excluded (adapter-interactive 16 KiB, A/A 6.77%), retained in [raw](raw/). All 51,200 timed reads exact including the excluded attempt; 18 untimed full decodes and 3 × 2 × (6144 + 1536 + 384 + 3 × 256) = 52,992 untimed block and trace comparisons exact. Recomputed all attempt p50/p99, A/A, delta and verdict independently from raw timing arrays: zero discrepancies. See [independent summary](raw/independent.json). Prediction: FAST within ±3% HIT (all); nightly interactive 4/16 KiB literal +0–3% range MISS (+3.54/+3.64%) but acceptance PASS after A/A. Standalone 4 KiB HIT, 16 KiB outside +0–3% estimate on the faster side (-4.26%); both 64 KiB estimates HIT. No posthoc gate change.

[Structural audit](raw/structural.json): FAST archive hashes unchanged vs 2.14.0; each v2 prefix byte-for-byte identical to v2.14.0 via SHA-256, with appended `AXBSUM01` trailer of exactly 49,176 / 12,312 / 3,096 B (24+8*number of blocks). Candidate C99 checks each output block's XXH3-64; source enables frame-sum skip on this path with valid trailer. Extra untimed negative control [digest_probe.cpp](digest_probe.cpp): flipped first block digest only, C99 returned -2 for first request and exact 4096 B for request in unaffected next block for all three g ([log](digest_checks.txt)). Whole and region correctness gates in the original probe were unmodified. No general corruption coverage claim.

## Repeat
Checkout the three exact source SHAs in separate directories `oldfast`, `oldinteractive`, `new`, from `https://github.com/yasha1971-coder/aceapex.git`, using the versions in [meta](raw/meta.json). For each source directory, run:
```sh
g++ -O3 -std=c++17 -DACEAPEX_CLI -DAX_NO_BWT src/aceapex_api.cpp -o aceapex -lzstd -pthread
gcc -O3 -std=c99 -c c/aceapex_decode.c -o decoder.o
g++ -O3 -std=c++17 -Ic /path/to/hw-apex-bench/benchmarks/compressed-access/hw-apex-214/probe.cpp decoder.o -lzstd -o probe
```
From hw-apex-bench use a new output directory; same system libzstd 1.5.7, no checksum-control macros or overrides:
```sh
env -u AX_BSUM -u AX_REGION_FRAME_SUMS -u AXBS_NO_DIGEST flock -x /tmp/hw214-timing.lock taskset -c 2 python3 benchmarks/compressed-access/hw-apex-214/run.py /path/to/dep-dir /path/to/new-output-dir timing
g++ -O3 -std=c++17 -I/path/to/dep-dir/new/c benchmarks/compressed-access/hw-apex-214/trailer/digest_probe.cpp /path/to/dep-dir/new/decoder.o -lzstd -o /tmp/digest_probe
for g in 4096 16384 65536; do /tmp/digest_probe /path/to/new-output-dir/fixture /path/to/new-output-dir/nightly-interactive-$g-new.aet "$g"; done
```
Use a permitted isolated affinity if CPU 2 unavailable. New timing needs same-run baselines; do not compare absolute times across VMs. All historic, active pins and showcase unchanged. Owner decides next step. Keep #160 Draft; the original 2.14.0 FAIL result remains intact.
