# FAST-2 step 2 preregistration

**Decision.** Silesia, fast 7 v3 archive from step 1 (88,580,614 bytes,
41.79365439%). Keep every compressed byte unchanged. Compare stock ACEAPEX
with A (masked token copies), B (match-source prefetch) and A+B. Reject an
individual change below +3% against same-run stock. Keep that verdict
separate from interaction in A+B. The series goal is D ≥ same-run misa77 3,
tested before rounding. Step 1 required +13.12%.

**Prediction.** A clears +3% with 30% probability, and should reduce the
bad-speculation share by at least 2 pp with 60% probability. I expect
masked copies to cost some throughput even without added output stores.
B clears +3% with 25% probability. The 1–2-token lead is short and shares
the destination-pointer dependency, so prefetch may help only part of the
load wait. I give A+B 10% probability of reaching same-run misa77 3.
Neither successful counter movement nor a speed gain below the gate will be
called a pass.

**Design.** Specialize only the fast 7 minimum match of 8. Preserve block
validation, guarded-run room, escape and tail copies. A uses x86 byte masks
and saturating length-to-mask conversion for the common literals and
short matches. It retains rare escapes, bounds checks and the tail beyond
64 match bytes. No extra wide output stores for short tokens. B issues
a read prefetch within the current output block for the source of the
match two direct tokens ahead when the offsets are known, otherwise one
ahead when possible. No cross-block scheduling or extra token buffer.
Use the same isolated kernel with both switches disabled as an additional
control for any cost of extracting the prototype. Compare the gain against
that control too if it differs from stock. ACEAPEX source and archives are
read-only. A uses AVX-512BW/BMI2 on the measured Zen 4 host.

**Pins and arbiter.** ACEAPEX dev 90ebb29ca7f100802cec5ca57e5e2868d6c1aac6,
misa77 0.9.0 8d437fe4222ea83d3cccfd14067d209139ceb679. Reuse the step 1
silesia and both verified archives with SHA-256 checks. On ace-core, CPU0,
one thread, acquire OVH-BENCH for each observation. Require load1 <0.30 at
both boundaries, pre-touch the full output, warm up ≥250 ms, time ≥1 s,
and check the restored bytes before and after. A/A: five alternating
stock self-pairs, median difference ≤2%. Five rotated and reversed
observations per case, medians. Keep all rejected attempts. Use the
same-window Zen 4 level-1 top-down group from step 1 plus the backend
no-retire group for stock, controls and all three prototypes.
