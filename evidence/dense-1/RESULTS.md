# HW-DENSE-1 — byte-aligned dense LZ

The smallest dense-1 archive on Silesia is 66,844,915 B
(31.53843%), 2.47%
smaller than misa77 6. The archive includes the full command table,
escape descriptors, stream sizes and padding.

## Full wire sizes

| Window, MiB | Penalty | Archive B | Stored % | Commands / KiB | Escapes, % of commands | Offsets, % of archive |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 0 | 69,819,946 | 32.94209 | 75.4 | 9.59 | 42.41 |
| 1 | 1 | 71,135,239 | 33.56267 | 67.0 | 13.96 | 34.01 |
| 1 | 2 | 74,739,935 | 35.26342 | 59.2 | 18.40 | 26.67 |
| 4 | 0 | 67,675,316 | 31.93022 | 74.1 | 9.18 | 44.34 |
| 4 | 1 | 69,303,317 | 32.69834 | 65.2 | 14.38 | 34.78 |
| 4 | 2 | 73,130,015 | 34.50383 | 58.1 | 18.68 | 27.12 |
| 16 | 0 | 66,844,915 | 31.53843 | 73.5 | 8.92 | 45.04 |
| 16 | 1 | 68,565,158 | 32.35006 | 64.7 | 14.43 | 35.15 |
| 16 | 2 | 72,472,576 | 34.19364 | 57.7 | 18.74 | 27.35 |

All nine archives restored the 211,947,520 B Silesia tar exactly.
The ASan/UBSan and release builds agreed on the window-boundary
checks at 1, 4 and 16 MiB, valid repeat after an explicit offset,
rejection of a first repeat in the next frame, final bytes and
output canaries. No codec source from misa77 is included.

With a 16 MiB window, moving from penalty 0 to 1 cuts the number
of commands and offset bytes while raising the literal and escape
counts. The offset stream shrinks from 45.04%
to 35.15% of the archive.
These are byte and operation counts. The speed test evaluates
the overall decoder cost. [Format](FORMAT.md) · [Reproduction](REPRODUCE.md)

## Decode screening

| Codec or window–penalty | Archive B | Stored % | Median D, MB/s | Pareto |
|---|---:|---:|---:|---|
| misa77 13 | 52,598,845 | 24.81692 | 5,248.38 | Yes |
| misa77 11 | 58,060,327 | 27.39373 | 4,870.31 | No |
| w16-p0 | 66,844,915 | 31.53843 | 3,434.17 | No |
| w4-p0 | 67,675,316 | 31.93022 | 3,449.61 | No |
| misa77 6 | 68,541,226 | 32.33877 | 10,231.76 | Yes |
| w16-p1 | 68,565,158 | 32.35006 | 3,326.61 | No |
| w4-p1 | 69,303,317 | 32.69834 | 3,361.66 | No |
| w1-p0 | 69,819,946 | 32.94209 | 3,433.10 | No |
| w1-p1 | 71,135,239 | 33.56267 | 3,337.79 | No |
| w16-p2 | 72,472,576 | 34.19364 | 3,230.93 | No |
| w4-p2 | 73,130,015 | 34.50383 | 3,233.98 | No |
| w1-p2 | 74,739,935 | 35.26342 | 3,208.14 | No |
| misa77 5 | 80,028,646 | 37.75871 | 10,885.61 | Yes |
| misa77 3 | 90,280,397 | 42.59564 | 12,165.82 | Yes |

The fastest dense-1 point, 4 MiB / penalty 0, reaches **3,449.61 MB/s**
at **31.93022%**. Its D is 0.337× misa77 6 and 0.317×
misa77 5. It needs 2.61× its measured D to clear 9,000 MB/s.
No point clears the strict 34% size and 9,000 MB/s throughput gates
together. The preregistered stop excludes the 15-pair confirmations.
All nine dense-1 points are dominated by misa77 13 in this comparison.

misa77 6 A/A was 0.1107% before and 0.1625% after (≤0.5% gate). The
closing series waited for the host load gate. The journal contains
62 CLEAN, 48 LOADED and two WAIT observations. The accepted
observations restored Silesia exactly, under OVH-BENCH on EPYC 4344P
CPU0, one thread, with full 2 MiB backing and ≥250 ms warm-up
followed by ≥1 s timed.

The binary's disassembly shows the four inlined pairs of 16-byte
literal stores and 32-byte match stores. The test measures each
decoder end to end. It does not isolate the time spent in the direct
and checked paths. The density landed below both forecast bands.
The best throughput missed both D bands and the two joint goals.
[Unrounded results](speed.json) · [Preregistration](CALIBRATION.md) ·
[Raw receipts](receipts.tar.gz), SHA-256
`524f1093c91c15f9c6cea08f4a0d327b0419ff85fb45c35d997fc153551aa4b8`.
