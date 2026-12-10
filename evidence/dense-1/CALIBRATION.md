# HW-DENSE-1 — preregistration

Card `f4a8ed9`, 2026-12-10 UTC. Silesia 211,947,520 B, SHA-256
`a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2`.
The goals use exact archival ceilings of 68,541,226 B (misa77 6)
and 80,028,646 B (misa77 5), plus at least the same-run D of the
respective reference. The continuation gate is strictly below 34%
of the input and D ≥9,000 MB/s. The measured archives include all
headers, lookup tables, escape bytes and safety padding.

| Endpoint | Card | HW |
|---|---:|---:|
| Dense prototype size and D | 32.6–33.8%, 8,500–11,000 MB/s | 32.3–34.0%, 6,500–9,800 MB/s |
| Both gates against misa77 6 | 20% | 5% |
| Both gates against misa77 5 | 35% | 15% |

The estimator at xqbpb `de9a4d1` finds the expected size class, with
roughly 64–80 commands/KiB before a real command table and framing.
At that density every extra instruction and decoded store matters.
Distant matches add memory latency, while the window and minimum
distance are encoder and format choices. The previous v3 optimum
was 37.93% at 9,341 MB/s. HW expects a distinct byte-aligned format
to reduce bytes by several points. It leaves the hot dependency on
the prior distance and the cost of accessing matches outside L2.

Use an original three-stream format with a self-described table of
common literal/match lengths and repeat/1/2/3-byte distances. An escape
stores a full descriptor. Distances start at 32 B, cover the selected
window inclusively, and use no initial repeat value. Match lengths
of 4–32 use one fixed 32 B copy in the guarded AVX2 path, with four
commands per group. Literal-only records, longer matches, escape
records and buffer tails use an exact checked path. Blocks are
independent and may exceed the window to cover the exact upper bound.

Use the estimator's hash-chain, forward parse, and one retained
repeat state per position. Verify every selected match and cap both
repeat and chain lengths to each parse segment. Count the real
archive first. Test windows 1/4/16 MiB with penalty 0/1/2 model bytes
per match token plus one quarter of that charge per distance tier
above 32 KiB, 256 KiB, and 1 MiB. Permit lengths up to 64 so the
encoder can trade a second 32 B store for one fewer command. Stop
by bytes if the entire grid is ≥34%. Otherwise consider candidates
under 34% and a compact Pareto subset for the misa77 5 comparison.

Round-trip Silesia and boundaries (exactly the window, repeat at
the start of a block, final bytes and corrupt lengths). Speed is
single-threaded ace-core CPU0 under OVH-BENCH, identical full 2 MiB
backing, ≥250 ms warm-up, and ≥1 s per observation. Require A/A
≤0.5% and 15 alternating pairs for the best candidates against
misa77 6 and 5. Keep other misa77 3/11/13 rows in the same harness
for the Pareto comparison. Use no code from misa77 in the prototype.

## Speed screening before timing

Use three common rounds for archives no larger than misa77 5 and
all five reference levels. Compare the medians over five A/A pairs
of misa77 6 before and after. Only if the strict 34% / 9,000 MB/s
gate passes, confirm a separate candidate against each of levels 6
and 5. Select by the smaller of the worst relative gaps in size or
throughput, with ties settled by smaller size then higher D. The
confirmation still requires 15 alternating pairs per reference.
