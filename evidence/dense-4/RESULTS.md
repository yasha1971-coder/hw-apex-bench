# HW-DENSE-4 on Silesia

The frozen Fixed2 archive meets the size limit. The adapted decoder
misses the speed floor and reaches 0.265× same-run misa77 6 D.

| Phase and point | Complete archive B | Stored | Median D, MB/s |
|---|---:|---:|---:|
| Explicit diagnostic | 81,678,808 | 38.53728% | 3,869.44 |
| misa77 6, explicit phase | 68,541,226 | 32.33877% | 10,121.83 |
| Frozen Fixed2 port | 68,517,290 | 32.32748% | 2,672.01 |
| misa77 6, final phase | 68,541,226 | 32.33877% | 10,075.94 |

All 15 final pairs favor misa77 6 on D. One accepted reference
observation gave 9,289.56 MB/s at load1 0.25 at both boundaries.
It remains in the journal and in the registered median.

The four A/A gaps are 0.0067% and 0.3661% for the explicit phase,
0.0180% and 0.4779% for Fixed2, against a 0.5% limit. CPU2, one worker,
OVH-BENCH, load1 <0.30 at both boundaries, at least 250 ms of warm-up
and at least 1 s timed for every speed observation. All 92 CLEAN
observations recovered Silesia byte for byte with full 2 MiB mapping
coverage for both measured buffers. The journals retain all 77 LOADED
attempts. Release and ASan/UBSan edge cases passed on the local
validation build. [Fixed2 result](fixed-result.json) · [Verified normalization](summary.json) ·
[Toolchain](toolchain.txt) · [Fixed2 release edges](fixed-edges-release.txt) · [Fixed2 sanitizer edges](fixed-edges-asan.txt)

## Explicit-offset diagnostic

The diagnostic transcodes the frozen Fixed2 parse into four-byte records.
One byte indexes the length descriptor and three bytes carry an explicit
distance. The transcode resolves 1,100,480 repeats and preserves all
15,166,083 commands, literal bytes and frame boundaries. It stores
81,678,808 B (38.53728%). The byte limit applies to the final Fixed2 point.
[Archive hashes](archives.sha256) · [Transcode receipt](explicit.json)

The diagnostic reaches 3,869.44 MB/s versus 10,121.83 MB/s for misa77 6
in five alternating CPU2 pairs. Its A/A is 0.0067% before and 0.3661%
after, both within 0.5%. The instruction count is 47.27 per diagnostic
command. The 6,000 MB/s floor is missed before introducing repeat state
or an offset-suffix stream into the hot loop. [Early paired result](explicit-result.json)

The direct loop has the original fast 9 four-command structure with one
16 B literal vector store and one 32 B match vector store. The trace
counts 12,662,557 calls to the direct path, or 83.49% of commands. There
are 2,503,526 checked commands, including 1,271,545 descriptor escapes.
Of the checked commands, 2,501,272 encounter a non-direct command shape,
97 hit the conservative history bound and 2,157 hit the group tail guard.
The FAST-2 reference B parse has 98.45% short pairs by length. That shape
count does not classify every runtime branch on the reference.
[Path census](explicit-paths.json) · [Original fast 9 study][step9]

The port adds a dependent descriptor-table load to the original packed
control-word decode, and checks descriptor eligibility and history in
the loop. Frequent checked commands interrupt the unroll more often.
The cold machine code adds stream checks and may call `memcpy` for a
variable-length literal or match. The original reference decodes lengths
from the word and needs no descriptor-table load. This comparison covers
the measured archives, which differ in parse, match-distance distribution
and the number of commands per decoded byte. It cannot isolate the D
cost of one instruction or of one class of offset.
[Explicit hot loop](explicit_block.asm) · [Explicit checked path](explicit_checked.asm) ·
[Fast 9 control loop](wide_copy_decode.asm)

## Frozen Fixed2 port

The final decoder retains the exact archived bytes at 68,517,290 B
(32.32748%), SHA-256 `139a3fa5ef2f49a5c1ae1691ec2fbf168a9238ccae1e5f695a89fdf64b6a1ab4`.
It moves the working pointers and previous distance into an isolated
hot loop and uses a packed metadata row. Invalid short-path entries carry
an invalid-distance flag, so the direct loop tests one combined distance
condition per command. Explicit distances still load the optional high
suffix and advance a separate pointer. Repeats still depend on the
previous decoded distance. The exact cold path and wire framing retain
the original validation contract.
In the compiled hot loop, each direct command loads a control word, a
suffix word and a table row, then uses a branch to select repeated
distance or reconstruct an explicit one. The four-command body still
contains the four pairs of vector loads and stores. [Frozen port source](fixed_port.h) ·
[Fixed2 hot loop](fixed_hot.asm) · [Fixed2 group setup](fixed_block.asm)

A static slice from the first to the second control-word load in each
compiled quartet has 27 instructions in fast 9, 22 in the explicit
port and 36 in Fixed2's fall-through explicit-distance route. These
slices exclude group entry, fallback and the loop back edge. They
include compiler scheduling across adjacent commands, so the PMU
comparison below uses the entire decode interval. Removing a few
instructions from a short-path slice did not reproduce fast 9's cost
per decoded byte on the dense parse.

## Decode-only profile on CPU2

| Point | Cycles/B | Instructions/B | Branch misses/B | Load dispatches/B | Store dispatches/B | L1D fills/B | L2 misses/B |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fast 9 decoder A, B parse | 0.442 | 1.626 | 0.00138 | 0.188 | 0.126 | 0.04164 | 0.00086 |
| Explicit diagnostic | 1.344 | 3.382 | 0.01814 | 0.897 | 0.453 | 0.06044 | 0.02227 |
| Original Fixed2, final phase | 1.641 | 4.780 | 0.02048 | 1.818 | 0.527 | 0.06306 | 0.02199 |
| Frozen Fixed2 port | 1.945 | 5.365 | 0.02090 | 1.501 | 0.744 | 0.06433 | 0.02217 |
| misa77 6, final phase | 0.514 | 1.379 | 0.00160 | 0.373 | 0.142 | 0.05260 | 0.00628 |

One accepted capture per event group and point, with 100% coverage.
The fast 9 control was profiled at 11,779.16 MB/s in its core capture.
The two Fixed2 decoders share the same 73.27 commands/KiB. The port rises
from 66.80 to 74.97 instructions per command, +12.24% instructions/B
and +41.31% store dispatches/B. The original's core capture was
3,140.27 MB/s and the port's 2,663.94 MB/s. The port's hot-entry calls
save caller state, and the disassembly shows extra suffix assembly and
previous-distance selection. The PMU totals include those operations,
frame setup and all checked paths. Dispatches count operations.
[Raw explicit observations](explicit-observations.jsonl) · [Raw Fixed2 observations](fixed-observations.jsonl)

## Forecast versus result

The explicit diagnostic's 47.27 instructions per command fall within
the HW forecast of 35–52. Its D misses the forecast of 5,000–8,000 MB/s.
The final port misses both instruction forecasts (HW 42–60, coordinator
26–34), both D ranges (HW 4,300–7,000, coordinator 8,000–11,500 MB/s),
and the 6,000 MB/s floor. It preserves the preregistered byte target.
The explicit phase already missed the floor before adding repeat state.
The same-archive control also shows that the Fixed2 implementation adds
work relative to the original decoder. [Preregistration](CALIBRATION.md)

[step9]: https://github.com/yasha1971-coder/hw-apex-bench/tree/81fda9da400ac124264a0c62ad56fc47d9a692e1/evidence/fast2-step9
