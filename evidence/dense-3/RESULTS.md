# HW-DENSE-3 on Silesia

Repricing fixed2 meets the byte target and misses the speed gate.

| Point | Archive B | Archive / input | Median D, MB/s |
|---|---:|---:|---:|
| misa77 6 | 68,541,226 | 32.33877% | 10,207.88 |
| Fixed2, dense-1 parse | 68,750,941 | 32.43772% | 3,094.81 |
| Fixed2, repriced parse | 68,517,290 | 32.32748% | 3,166.78 |

The repriced point reaches 0.310× the paired reference at an archive
0.0349% smaller. Both fixed2 points missed the 7,000 MB/s continuation
gate. The 15-pair confirmation was therefore skipped.

Five alternating screening rounds ran on CPU0 of the EPYC 4344P under
OVH-BENCH. The misa77 6 A/A gaps were 0.0363% before and 0.2450% after,
both within the 0.5% limit. All 38 CLEAN observations restored Silesia
byte for byte with full 2 MiB page backing for the archive and output
buffers. Timed speed observations ran for at least 1 s after at least
250 ms of warm-up, with load1 below 0.30 at both boundaries. The journal
retains 23 LOADED attempts and one admission WAIT. [Exact results](result.json) ·
[Binary and archive hashes](artifacts.sha256) · [Toolchain](toolchain.txt)

## Fixed-command byte gate

All three eligible dense-1 parses round-tripped in full and reproduced
their published archive hashes. The other six published archives already
exceed 32.6%. On a fixed parse, pulling offset bytes into a fixed record
only adds space to the complete original archive. The frame headers and
padding are charged to each projection.

| Saved parse | Dense-1 B | Fixed2 B | Fixed2 % | Fixed3 B | Fixed3 % | Fixed3 floor without escapes |
|---|---:|---:|---:|---:|---:|---:|
| w4-p0 | 67,675,316 | 69,598,478 | 32.83760 | 73,664,828 | 34.75616 | 70,850,692 B (33.42841%) |
| w16-p0 | 66,844,915 | 68,750,941 | 32.43772 | 72,748,668 | 34.32391 | 70,033,130 B (33.04267%) |
| w16-p1 | 68,565,158 | 70,655,491 | 33.33631 | 74,606,667 | 35.20054 | 70,743,859 B (33.37801%) |

Only two-byte w16-p0 clears the 69,094,891 B early gate. On that parse it
adds 1,906,026 B, including 1,905,970 width-zero commands that reserve an
otherwise unused low-offset byte. Another 2,091,757 commands have one-byte
explicit offsets and would waste one further byte at the three-byte
stride. The remaining 11,222,962 records carry one or two bytes of offset
suffix with fixed2. Keeping separate suffixes preserves the byte budget
and leaves a suffix pointer and memory dependency in the direct loop.

The actual transcode is 68,750,941 B, an exact match to the byte census.
Its density is 73.54 commands/KiB. At the reference's approximately
63.9 tokens/KiB and 22.1 instructions/token, matching its instruction work
per decoded byte would need about 19.2 instructions per transcode command.
[Census w4-p0](w4-p0.census.json) · [Census w16-p0](w16-p0.census.json) ·
[Census w16-p1](w16-p1.census.json) · [Wire format](FORMAT.md)

Repricing the 16 MiB, penalty-zero parse gives 68,517,290 B (32.32748%),
233,651 B below the transcode and 23,936 B below misa77 6. It emits
15,166,083 commands (73.27/KiB) and 1,271,545 escapes. Both archive
round trips and the release and ASan/UBSan edge checks passed on the
local x86-64 GCC 13.3 build. The ACE host verifies the same complete
archive hashes and compares the decoded output against Silesia in
every accepted observation. [Encoder receipts](fixed-reprice.json) ·
[Transcode](fixed-old.json) · [Archive hashes](fixed.sha256)

## Decode work

| Metric | misa77 6 | Fixed2 transcode | Fixed2 repriced |
|---|---:|---:|---:|
| Cycles per command | ≈8.25 | 23.63 | 23.42 |
| Retired instructions per command | ≈22.10 | 66.87 | 66.80 |
| Retired branches per command | ≈1.83 | 8.71 | 8.65 |
| Branch misses per command | ≈0.0246 | 0.3082 | 0.2871 |
| Cycles per decoded byte | 0.515 | 1.697 | 1.676 |
| Retired instructions per decoded byte | 1.379 | 4.802 | 4.780 |

One decode-only PMU capture per point at 100% coverage. The misa77 6
per-token denominator is the earlier approximate 63.9 tokens/KiB. Per-byte
values use the exact input length and timed iteration count. The new stride
retired 3.46× the reference instructions per decoded byte on the repriced
archive. The current two-byte command still has a dependent lookup,
offset-suffix advance, history bound and variable-length output advances.
The PMU group measures their total cost together with copies and checked
paths. The three-byte option would also need a different parse to fit its
byte budget. [Raw attempts and counters](observations.jsonl)

## Forecast versus result

The exact best byte projection of 32.43772% landed in both forecast
intervals. The fixed2 point subsequently achieved the joint byte limit.
The measured 66.80 instructions per command and 3,166.78 MB/s missed
the HW and coordinator speed forecasts and the continuation gate.
On this corpus a further format trial needs a design that removes work
in the direct loop while retaining the density. The fixed2 change alone
did not provide that reduction.
