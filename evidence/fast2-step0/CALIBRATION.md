# FAST-2 step 0 preregistration

**Decision.** Determine whether independent-block scheduling closes the
single-thread decode gap to misa77 level 3 and whether one-byte commands close
the size gap. Final target on silesia is at most 42.60% of the input and decode
throughput at least that of same-run misa77 level 3. The current fast bitstream
and shipped decoder are frozen. The byte count is a format calculation.

**Pins.** ACEAPEX dev 90ebb29ca7f100802cec5ca57e5e2868d6c1aac6, misa77 0.9.0
8d437fe4222ea83d3cccfd14067d209139ceb679. Silesia ref tar (211947520 bytes)
SHA-256 a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2.
DEV-2 is the ordered 41943040 bytes of the seven pieces in DEV2_LOCK.json.
Check each piece against that lock before the count.

**Predictions.** Yakov expects K=2/4 to improve D by 20–60%. ChatGPT expects a
best gain of 0–20% (60% probability), and assigns 35% that a variant clears
+10% at either level. A previous full-output test on this machine penalized
extra output stores, so overlapping independent chains may improve compute
without moving the whole-buffer bandwidth ceiling. Kill the scheduling route
if neither K reaches +10% versus stock at either level. An identical K=1
factored loop tests the cost of exposing a per-token scheduling point.

The compact count will bring at least one ACEAPEX level down to 42.60% on
silesia (70%) and fast 3 to 42.60% (35%). For dedicated performance counters,
expect pending L2 fills and measurable DRAM fetches. Cycles with pending
fills, stalled dispatch cycles, and the change between K=1 and K=2/4 are
reported as separate evidence. They cannot identify disjoint memory-wait
and dependency shares by subtraction.

**Arbiter.** Verify exact reconstructions and SHA-256 of the two inputs.
Use exactly the same fast archive for stock/K=1/2/4. Compare one pinned core
on ace-core under /run/lock/ovh-bench.lock with load1 < 0.30 at both
boundaries. Run stock vs itself first at fast 1 and 3, 5 alternating pairs,
relative deviation between medians <=2% at each. Run five order-rotated
observations of each decoder and misa77 3 with the complete output written
to memory. Use >=250 ms warmup and >=1 s timed decode per observation, and
pre-touch the full output. Report medians and same-run misa77 D. Keep rejected
observations, and check reconstructed bytes before and after timing.

**Byte model.** Fixed outer and block metadata, tail bytes, padding, literal
payload, and parse are held at their present sizes. One command byte encodes
8 literal-length classes (0–6 inline, 7+ escape), 8 match-length classes
(4–10 inline, 11+ escape) and 4 distance modes (repeat, 1/2/3 bytes).
An escaped length adds ULEB128 of length minus its escape threshold. Encode
distance minus one, shortest width, unless equal to the last match distance
in this block. The first match cannot use repeat. Levels fast 3/4/7/8 and
misa77 3/5/6 are counted on both corpora. Also report a lower bound under
this fixed parse and metadata with zero length extension cost. No byte or
speed result from the two experiments is combined into an observed point.
