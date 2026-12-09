# HW-FAST9-2 — TurboBench and the paired fast 9 runner

The original [FAST9-1](../fast9-tb/RESULTS.md) runs put fast 9 at −2.7712%
versus misa77 3 in TurboBench and +0.6043% in the paired runner, a gap of
3.3755 percentage points. The frozen archives are 90,023,179 B (fast 9)
and 90,280,397 B (misa77 3) for 211,947,520 B of Silesia. All timed
observations here used one thread on ace-core CPU0, the common OVH-BENCH
lock, and full byte comparison before and after timing. Accepted observations
meet load1 <0.30 at both boundaries.

## Decoder dispatch

The pinned TurboBench binary used the robot's static build settings and codec
recipes, GCC 11.4.0, and the FAST9-1 local codec subset and fast 8/9 registry
extension. The actual ACEAPEX object was built with `-O3 -march=haswell` and
selects the wide A path at runtime for an AVX2-capable CPU and minmatch 5.
The misa77 archive library used `-O3 -march=x86-64`, with runtime AVX2
selection. At 199 user-cycle samples/s inside that same TurboBench ELF on
an 8 MiB Silesia prefix, 597 of 3,417 samples landed in
`axw::dec_wide<16,32>` and 598 in `misa77_light_safe_kernel_avx2`.
The sampled TurboBench fast 9 dispatch used A. The separate tuning build
can force the ACEAPEX fallback while keeping the codec object identical
between its automatic and forced conditions. The fallback can still contain
AVX2 instructions. [Build flags](toolchain.txt) · [Perf counts](path-samples.txt)

## Allocation and timing

The exact TurboBench executable placed both large codec buffers at offset
16 B modulo 4 KiB on full Silesia. FAST9-1 saw 4 KiB pages and zero
anonymous huge pages in its large mapping. Each diagnostic observation
checked the relevant `/proc/self/smaps` mappings. The huge reference used
page-aligned input and output backed by 2 MiB pages. The corrected malloc
condition used TurboBench's three reserve sizes in the same order, offset
16 B for input and output, zero huge page backing, and explicit volatile
zero writes. The initial malloc experiment stopped at A/A pair 3 after
three misses (1.3313%, 2.3695%, 1.7843%). GCC had folded its allocation
and zero fill into `calloc`. The revised harness uses volatile stores,
as TurboBench does, and supplies a fresh huge-page reference for the
corrected allocation and joint checks. [Full offsets](full-offsets.txt) ·
[Allocation correction](CALIBRATION.md#allocation-correction-before-the-repeat)

TurboBench's default 1 GiB input block lets both codecs decode the full
Silesia file in one call per iteration. The robot's `-i1,3` uses a first
decode batch of at least 1 s to choose the iteration count, then takes
the shortest batch over up to three batches. The decode loop has no
250 ms codec warm-up. The diagnostic timing variant uses three batches
after one verified priming decode. Its steady variant uses that same
priming decode, ≥250 ms of warm-up and a single timed batch of ≥1 s.
The diagnostic reuses the exact archives and codec objects. Its timing
comparison isolates these loop choices without reproducing TurboBench's
preceding compression or plugin instrumentation. [Reproduction](REPRODUCE.md)

## Throughput and attribution

| Condition | Fast 9 D, MB/s | misa77 3 D, MB/s | Fast 9 margin, % | Δ, pp | Wins / 5 | Max accepted A/A, % |
|---|---:|---:|---:|---:|---:|---:|
| Reference (2 MiB, steady) | 12107.03 | 12092.40 | +0.121 | 0.000 | 4 | 0.3135 |
| Original malloc (2/5 A/A pairs) | — | — | — | — | — | 0.4862 |
| TurboBench-like timer only | 12132.81 | 12107.95 | +0.205 | +0.084 | 4 | 0.3464 |
| Fresh 2 MiB reference | 12156.48 | 12075.70 | +0.669 | 0.000 | 5 | 0.3096 |
| TurboBench allocation only (4 KiB, +16 B) | 10197.92 | 10326.09 | −1.241 | −1.910 | 1 | 0.2445 |
| TurboBench allocation and timer | 10182.78 | 10326.64 | −1.393 | −2.062 | 1 | 0.3190 |
| Tuning build, automatic dispatch | 12116.14 | 12096.94 | +0.159 | +0.038 | 2 | 0.3915 |
| Tuning build, forced fallback | 11331.47 | 12098.93 | −6.343 | −6.502 | 0 | 0.4075 |

Delta is relative to the original 2 MiB reference for the timing-only
case, the fresh 2 MiB reference for allocation and joint cases, and
the tuning-auto row for forced fallback. Throughput is the median of
five alternating observations per codec. The margin uses unrounded
medians. The corrected malloc series passed all five A/A controls
after four rejected attempts (6.3373%, 8.0450%, 0.6138%, and 8.7341%).
The ordinary-page data include more than one throughput cluster.
The checked journal keeps every attempt, including 130 LOADED, 82 WAIT
and 166 CLEAN individual observations. CLEAN observations in an A/A
pair that exceeds 0.5% stay excluded from the accepted A/A pairs.

TurboBench-style memory shifted the margin by −1.9103 pp with the
unchanged steady timer. The timing-only shift was +0.0844 pp. Together
they shifted the margin by −2.0621 pp, about 61% of the original
3.3755 pp gap. The joint case passed the 2 pp threshold. The isolated
memory case fell short by 0.0897 pp. Roughly 1.31 pp of the original
gap remains unaccounted for. The allocation change combines page
backing, alignment and reserve layout, so this test cannot split
their contributions. The fallback control cost 6.5019 pp relative
to tuning-auto. TurboBench sampled the wide A path in production.

HW's forecast for the isolated memory shift (−1.5 to −4.0 pp) and
the timer shift (within ±1 pp) both matched. The card's leading
no-AVX2-A explanation failed. The remaining gap and the ordinary-page
A/A retries limit further attribution. For TurboBench parity, keep
its measured row as the judge. The current evidence calls for
matching the benchmark layout before drawing conclusions from the
huge-page runner. No codec changes were made.

[Raw observations](observations.jsonl), SHA-256
`8129c93cec23aed3bb1abfaf8f8368cf4d42f0bcac75edd60497e931d64bc089`. [Preregistration](CALIBRATION.md)
