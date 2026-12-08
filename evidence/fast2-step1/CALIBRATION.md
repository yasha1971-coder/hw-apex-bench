# FAST-2 step 1 preregistration

**Decision.** On silesia, compare stock fast 4–8 with stock misa77 3, 5,
and 6 in full-buffer one-thread decode. A reference is covered if the
complete fast archive has at most as many bytes and median decode
throughput is at least as high, compared before rounding. Report exact
dominance and the nondominated set across all eight points.

**Prediction.** I give a 20% chance that a stock fast level covers
misa77 3 and a 5% chance for each of misa77 5 and 6. Fast 7 is my
most likely closest point to misa77 3. I expect it to store below
42.60% and decode at 0.78–0.99× misa77 3 (60% probability for the
speed interval). Fast 3 from step 0 hit 0.884× on this host, and fast 7
uses the same minimum match of 8 and a different parse. Fast 4/6/8
must pay for smaller matches at minimum match 5 or 12 as selected by
each level. For the selected candidate I give 55% odds that backend
bound is the largest non-retiring top-down bucket.

**Pins.** Reuse the step 0 native harness with the corrected perf FIFO and
both stock decoders, ACEAPEX dev 90ebb29ca7f100802cec5ca57e5e2868d6c1aac6 and
misa77 0.9.0 8d437fe4222ea83d3cccfd14067d209139ceb679. Silesia ref tar is
211947520 bytes and SHA-256
a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2.
Reuse verified archives where available. Build and verify missing fast
5 and 6 archives before timing.

**Arbiter.** Ace-core, CPU0, one thread, OVH-BENCH lock acquired for each
observation, load1 <0.30 on both boundaries. Verify bit-identical output
before and after each timed loop. Pre-touch full output, warm up ≥250 ms,
time ≥1 s. A/A uses five alternating fast 7 stock self-pairs and a
maximum 2% relative median difference. Stop comparisons if A/A fails.
Run all eight points five times, alternating codecs as far as possible,
with rotated/reversed order. Use the medians. Keep rejected attempts.

**Profile.** Select the fast row that maximizes the weaker of its two
relative margins against same-run misa77 3: 1−fast_bytes/misa_bytes and
fast_D/misa_D−1. Break ties by higher D, then lower byte count. After
timing, capture Zen 4 top-down PMU events for that row, decode-only with
the same admission and warm-up. Use Linux perf's AMD top-down formulas,
with raw event encodings if needed. Report slot shares as such, plus
cycles per output byte and backend memory/core split if measurable.
