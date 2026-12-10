# HW-MISA5-1 — encoder-only v3 parse

The exact byte optimum of the declared graph stores 80,388,330 B
(37.92841%). It saves 2,725,459 B from stock fast 8, a gain of
1.28591 percentage points. It clears the continuation size gate
and is 359,684 B above misa77 5. No candidate in this graph can meet
the joint target's archive-size constraint. The speed comparison
tests whether the denser parse also clears the continuation D gate.

## Encoder grid

| Window, KiB | λ, bytes per modeled cycle | Archive B | Stored % | Tokens | D screening |
|---:|---:|---:|---:|---:|---|
| 1,024 | 0 | 80,388,330 | 37.92841 | 11,472,007 | Admitted |
| 1,024 | 1/8 | 82,017,763 | 38.69720 | 9,868,429 | Above ceiling |
| 1,024 | 1/4 | 84,438,027 | 39.83912 | 8,444,564 | Above ceiling |
| 256 | 0 | 83,539,942 | 39.41539 | 11,544,870 | Above ceiling |
| 256 | 1/8 | 85,179,740 | 40.18907 | 9,932,146 | Above ceiling |
| 256 | 1/4 | 87,680,956 | 41.36918 | 8,435,907 | Above ceiling |
| 1,024 (search floor 6) | 0 | 82,005,839 | 38.69158 | 9,903,944 | Above ceiling |

Silesia, 211,947,520 B. Every archive in the grid was verified
byte-for-byte by the stock fast 9 API with XXH3 enabled. The parser
uses the v3 1 MiB blocks and fixed minmatch-5 format header.
Small exhaustive tests agreed with the suffix index and scored DP.
Only the first row clears the 81,418,208 B screening ceiling.

## Speed and Pareto comparison

| Codec | Archive B | Stored % | Median D, MB/s | Pareto |
|---|---:|---:|---:|---|
| misa77 6 | 68,541,226 | 32.33877 | 10,222.53 | Yes |
| misa77 5 | 80,028,646 | 37.75871 | 10,825.47 | Yes |
| v3 prototype | 80,388,330 | 37.92841 | 9,344.61 | No |
| misa77 3 | 90,280,397 | 42.59564 | 12,115.30 | Yes |

Five common rounds. Three misa77 levels form the Pareto set.
misa77 5 and 6 each store fewer bytes and decode faster than this
prototype. The 15 confirmation pairs put the prototype at
**9,340.86 MB/s** and misa77 5 at **10,858.28 MB/s**.
The prototype reached 0.860× the measured reference,
13.97% lower. It would need approximately
16.25% more D and 359,684 fewer bytes to meet
both targets. The prototype won 0/15 paired timings. The
continuation gate of ≥9,000 MB/s and ≥0.8 percentage points saved
was met. The joint target missed on both axes.

The decode order alternated on ace-core CPU0 (EPYC 4344P) with one
thread, verified 2 MiB backing and complete output in RAM. Each
accepted observation used load1 <0.30 at both boundaries, an exact
round trip, ≥250 ms warm-up and ≥1 s timed. The misa77 archive SHA-256 values use the pinned
FAST-2 step 1 references. Both families ran in the FAST9-1 paired
binary, so the observed misa77 5 D is specific to this setup.

The misa77 5 A/A gaps were 0.2458%
before and 0.4605% after, under the
0.5% gate. The journal keeps 70 CLEAN, 39
LOADED and 1 WAIT records. The comparison uses only
CLEAN observations. [Unrounded medians and samples](speed.json)

The card's and HW's size bands miss toward better compression. The
confirmed prototype D falls in the stated 9,000–9,600 MB/s band.
Both joint forecasts miss. Within the evaluated graph, increasing
the decoder-work weight spends the remaining archive-size allowance
before another point qualifies for D screening.

[Reproduction](REPRODUCE.md) · [Preregistration](CALIBRATION.md) ·
[Raw receipts](receipts.tar.gz), SHA-256
`c29eb6c94666530c034d36e9ca5bfcb1d24ae2ef959d7989c24bdd1fd4b728ca`.
