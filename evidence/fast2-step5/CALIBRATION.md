# FAST-2 step 5 preregistration

**A.** Profile the pinned stock fast 7 AVX2 loop first. Sample
user-mode retired instructions in a decode-only perf record window and
retain perf annotate, sampling counts, and addresses. Classify the sampled
instructions as token/length/offset parsing, safety and guard bounds,
literal and match copying/address updates, loop control, or other. Treat
the category shares as sampled estimates with PMU skid. Normalize estimates
with the independently measured instructions per token, and expose unassigned
or out-of-symbol samples.

**B.** Use an encoder-side post-parse pass over the stock fast 7 decisions.
Keep original v3 framing, integrity field, block boundaries, stock decoder
and silesia bytes. Compare three distinct rewritten parses. A prohibition on
distance <32 is already implied by the mandatory fast v3 distance >=64,
so every configuration includes it and the distance-only archive is stock.

- Cap 32 splits each selected match into pieces of at most 32 at the same
  distance. If the last remainder is shorter than fast 7's minimum match
  of 8, rebalance the final two pieces to keep both legal.
- Merge removes a match of length 8–16 between two nonempty literal runs
  of at most 16 when the combined literal run fits 32. This removes a token
  and keeps the new run in the same 32-byte literal copy class. Pick
  independent removals in ascending added bytes (match length minus four),
  then in block and token order. Spend at most the floor of 42.60% of the
  original minus the stock stored bytes. Keep the next match as selected.
- Combine the same merge decisions with cap 32. There is no new hash-chain
  search and the factors are not retuned on silesia after speed results.

**Prediction.** Fast v3 distance <32 has zero eligible tokens. The cap adds
enough command words that I give it 10% chance of staying within 42.60%.
I give +5% D a 20% chance for cap, 35% for merge and 20% for both. I give any
point meeting the joint goal a 10% chance. Step 4 needed about +19.5% D for
parity. A shorter match can reduce copy branches, but extra tokens and
the cost of literals have to be paid. I expect parsing and checks together
to account for more than a third of stock instruction samples (70%).

**Decision rule.** Reject an encoder variant below +5% D against the stock
fast 7 in this run. Joint target: D >= misa77 3 in the same run and archive
<=42.60%, checked before rounding.

**Arbiter.** Pinned stock codecs and silesia as step 4. Run on ace-core CPU0
with one thread (full output in RAM), the shared OVH-BENCH lock, load1
<0.30 at both boundaries, identical 2 MiB buffer alignment and verified
transparent huge-page backing, >=250 ms warmup and >=1 s timed loops.
Five alternating stock A/A pairs, <=2%, then five rotated/reversed speed
observations per unique case. Check full output before and after timing
and the stock archive integrity check after rewriting. Record a
decode-only hardware counter observation for each measured point.
