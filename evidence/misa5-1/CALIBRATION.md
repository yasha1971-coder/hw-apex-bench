# HW-MISA5-1 — preregistration

Card `28cb3ee`, 2026-12-10 UTC. Silesia 211,947,520 B, SHA-256
`a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2`.
Stock fast 8 stores 83,113,789 B (39.21432%). The joint target is at
most 80,028,646 B and at least the measured misa77 5 D. The first
continuation gate requires a gain of at least 0.8 percentage points
from exact fast 8 bytes and D ≥9,000 MB/s on the same input.

| Endpoint | Card | HW |
|---|---:|---:|
| Best point around 9,000–9,600 MB/s | 38.3–38.9% | 38.3–39.2%, 25% at or below the continuation size gate |
| Joint target | 25% | 8% |

The fast 8 prior already selects long matches and uses optimal parsing
over its hash-chain candidates. A capped 32 B parse did not get below
40.68%. A denser v3 parse needs the normal 33–64 B codes or escaped
matches. Each costs a four-byte token plus extensions and literals.
Fast 9's narrow AVX2 loop switches to 32/64 on sampled long matches.
That dispatch and the fixed token bytes are format/decoder constraints.
The source window and choice of candidate generator are encoder choices.

## Smallest informative experiment

Use an encoder-only prototype, with a suffix-array match finder per
existing v3 block and one longest source in each distance tier ending
at 32 KiB, 256 KiB, or the 1 MiB format limit. Preserve 64 B minimum
distance and header minmatch 5 for the unchanged fast 9 implementation.
The effective search minimum is a parameter (5 or 6). Start with an
exact byte objective, then charge decoder work in a deterministic
shortest-path solver over the declared match endpoints. Keep the direct
lengths and a disclosed bounded set of escape endpoints, including the
longest match. This gives an optimum for that graph. It is not a bound
for every possible v3 parse.

Grid when the first check admits it: window 256 KiB or 1 MiB and
λ = 0, 1/8, or 1/4 byte per estimated cycle. Repeat the leading
configuration at effective minmatch 6. Price tokens, literal classes,
match-copy classes, and distance tiers. Steps 8–11 measured roughly
8–9 cycles per direct fast token, and locality reduced L1/L2 demand
misses. Pricing estimates guide selection. Use measured D for gates.

Start with the 1 MiB, minmatch 5, λ=0 archive. At equal format overhead
its graph contains the smaller-window and higher-minmatch graphs. If
its exact byte count exceeds the continuation ceiling, the remaining
grid cannot pass on this graph; archive that fact without timing it.
If it passes by bytes, assess the grid with the unchanged fast 9
decoder. All archived candidates must restore byte-for-byte. Confirm the
best qualifying candidate with 15 alternating pairs against misa77 5
and A/A ≤0.5%, then put the measured points on the Pareto table with
misa77 3/5/6. A/A and all D measurements use OVH-BENCH on ace-core,
CPU0, one thread, fully backed 2 MiB input/output, ≥250 ms warm-up and
≥1 s timed per observation. Exact bytes and rates determine gates.

The decoder work score uses 8 units per match token, adds 0/2/4/7
for literal runs ending at 16/32/62/longer, 2 for matches above 32 B,
8 plus one unit per 64 B for escaped matches, and 0/1/2 by distance
tier. Units are model estimates. Screen with five alternating rounds
and take the smallest archive at D ≥9,000 MB/s. Confirm it in 15
alternating pairs against misa77 5. The difference between the two
lane medians in each five-pair self-comparison of misa77 5, before
and after the speed series, must be ≤0.5%.
