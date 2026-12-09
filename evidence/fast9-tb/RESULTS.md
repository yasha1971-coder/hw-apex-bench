# HW-FAST9-1 — product fast 9 on Silesia

Fast 9 stored 257,218 fewer bytes than misa77 3. On ace-core its decode
throughput was 2.77% lower in TurboBench and 0.60% higher in the 15-pair
runner. The registered 0.97× rejection threshold was passed in both
harnesses. The forecast bands missed in opposite directions.

## TurboBench

| Codec | Archive B | Stored % | C, MB/s | D, MB/s |
|---|---:|---:|---:|---:|
| fast 9 | 90,023,179 | 42.47428 | 1.16 | 10040.15 |
| fast 8 | 83,113,789 | 39.21432 | 1.35 | 8210.56 |
| misa77 3 | 90,280,397 | 42.59564 | 174.14 | 10326.31 |
| misa77 5 | 80,028,646 | 37.75871 | 26.61 | 9163.71 |
| zstd 3 | 66,133,500 | 31.20277 | 408.05 | 2081.08 |
| lz4 1 | 100,338,342 | 47.34113 | 984.80 | 6334.54 |

The run used `-U -i1,3` from the robot workflow, the explicit six-codec
list and `-C3` to fail immediately on a byte mismatch. All six rows passed
the whole-input comparison. Rates use the elapsed times in the raw TBB.
Fast 9 reached 0.972288× misa77 3 D and encoded about 150× slower.
The run held OVH-BENCH for 373 s, with start load1 0.09, end load1 1.12
and no foreign process above 10% CPU at either boundary. The long-run gate
uses start load1 and the foreign-process checks. The TB timing forecast
of ±1% was a MISS. [Raw TBB](silesia.tar.tbb) · [Run receipt](tb-provenance.txt)

## Paired runner

The product fast 9 archive is byte-identical to the penalty-4 prototype:
90,023,179 B (42.47428% of 211,947,520 B), 257,218 B smaller than the
90,280,397 B misa77 3 archive. Both codecs recovered the full input exactly.

Median D was 12,184.28 MB/s for fast 9 and 12,111.09 MB/s for misa77 3.
Fast 9 led by **0.6043% by medians** and won all 15 pairs. A/A median
differences were 0.1013% before and 0.1551% after (gate ≤0.5%). The journal
contains 90 CLEAN, 64 LOADED and two WAIT rows.

| Pair | Fast 9 D, MB/s | misa77 3 D, MB/s | Fast 9 change |
|---:|---:|---:|---:|
| 1 | 12197.79 | 12108.55 | +0.737% |
| 2 | 12149.42 | 12120.33 | +0.240% |
| 3 | 12159.55 | 12114.02 | +0.376% |
| 4 | 12184.28 | 12076.36 | +0.894% |
| 5 | 12186.12 | 12130.02 | +0.462% |
| 6 | 12168.36 | 12137.11 | +0.257% |
| 7 | 12205.14 | 12036.91 | +1.398% |
| 8 | 12164.82 | 12145.31 | +0.161% |
| 9 | 12191.45 | 12105.55 | +0.710% |
| 10 | 12171.59 | 12110.53 | +0.504% |
| 11 | 12193.05 | 12163.32 | +0.244% |
| 12 | 12172.14 | 12088.01 | +0.696% |
| 13 | 12200.66 | 12131.99 | +0.566% |
| 14 | 12194.37 | 12090.40 | +0.860% |
| 15 | 12176.27 | 12111.09 | +0.538% |

CPU0 on ace-core (EPYC 4344P), one thread, full 2 MiB page backing for
compressed input and output, ≥250 ms warm-up and ≥1 s timed per observation.
Each timing used OVH-BENCH and load1 <0.30 at both boundaries.
The preregistered ±0.3% paired margin missed on the high side.
[Raw pairs](paired.jsonl) · [Round trips](roundtrip.tsv) · [Archive hashes](paired.sha256)

## Build and comparison boundaries

TurboBench source is the revision used by the latest successful robot
release when the card ran. The local two-level registry extension enables
fast 8 and 9 without changing the selected codec calls. The stand uses
the robot's static settings and the selected codec recipes. The build
includes a subset of plugins, uses GCC 11.4.0 on Ubuntu 22.04, disables the
unused Rust plugins and builds supporting TurboRC code with GCC. Both
timing harnesses link the same ACEAPEX and misa77 object code. TurboBench
uses its upstream heap allocation on this build. The live mapping sample
during compression showed 4 KiB kernel pages and zero anonymous huge pages
in the large allocation. The paired runner requires 2 MiB backing on every
accepted row. This establishes a memory-method difference. The test does
not quantify its contribution to the throughput difference.
[Robot release](https://github.com/powturbo/TurboBench/actions/runs/48258271276)
· [Pinned workflow](https://github.com/powturbo/TurboBench/blob/70106b90bc7c6ad4932af3979f04edf6b3ab5075/.github/workflows/release.yml)
· [Build details](build-details.txt) · [Page sample](buffer-map.txt) · [Reproduction](REPRODUCE.md)
