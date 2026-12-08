# FAST-2 step 3 preregistration

**Decision.** Transcode the existing fast 7 silesia parse to the step 0
compact commands. Do not search or choose new matches. Compare stock fast 7,
compact, and misa77 3 at one thread on ace-core. Reject if compact gains
less than 10% against same-run stock. The joint goal is compact D at least
same-run misa77 3 at no more than 42.60% of the original, checked before
rounding.

**Prediction.** The materialized archive should be exactly 89,205,586 bytes
(42.08853%) from the previous byte count. I assign 20% to gaining at least
10% D and 10% to joint parity. The serial byte cursor and 6.49 MB of length
extensions may erase the narrower command advantage. I expect misa77 to
use fewer instructions per output byte (80%) and at least as many match
tokens per KiB as fast 7 (60%), with its smaller 32-byte match ceiling.

**Layout.** Use the fixed 68-byte header, block index, 12-byte block headers,
and 64-byte block pad from the count. Give the research stream a distinct
signature. Each block carries a command stream followed by the same literal
array and pad. One command consists of 3 bits for literal count, 3 bits for
match length code, and 2 bits for distance width (0 = repeat). Distances are
little endian distance minus one. Last distance starts invalid in each
block. Literal counts 0–6 and match lengths 4–10 are inline. Escape bases
7 and 11 add an unsigned LEB128 value. Store distance bytes first, then
literal and match escapes in that order. A bounded direct loop uses a single
packed token load and a slow fallback for multibyte escapes and block ends.
Keep the original literal bytes, terminal literal suffix and parse.

**Diagnostics.** Count one token per literal/match command, compare token
counts per 1,024 output bytes and mean match/literal lengths. Report literal
means including zero-length commands, plus the nonempty mean and terminal
suffix bytes separately. Parse misa77 light control forward and its literal
stream backward, checking reconstruction independently against the source.
Report decode-only core instructions and cycles per byte and per token
from the same scoped perf events.

**Arbiter.** The same silesia (211,947,520 bytes, SHA-256
a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2)
and step 2 archive hashes. Native stock pins remain ACEAPEX
90ebb29ca7f100802cec5ca57e5e2868d6c1aac6 and misa77
8d437fe4222ea83d3cccfd14067d209139ceb679. Compare CPU0, one thread, output
fully materialized in RAM, OVH-BENCH with load1 <0.30 at both boundaries.
Warm up ≥250 ms, time ≥1 s per observation, and compare full output
before and after each. Five alternating stock A/A self-pairs (≤2% difference)
before five rotated/reversed rounds and a decode-only perf observation per
case. Preserve all admission outcomes and check stored bytes and hashes.

## A/A recovery, before the second attempt

The first stock A/A gave 9,213.401 vs 9,634.380 MB/s (4.4671%, FAIL) in
five alternating pairs. Four load-rejected attempts were also recorded.
No comparative speed or perf observation was started. Idle boundary
frequency samples and load do not identify the cause of the two speed
clusters. Keep the failed series in evidence.

For the second attempt, allocate compressed input and the whole output with
2 MiB virtual alignment and request process-local transparent huge pages for
both. Page placement is a possible source of variation. Record actual backing
page bytes at setup and keep the source verification oracle outside timing.
Use these same buffers for all three cases. The host settings, pins, input,
archive layout, repetition count, timing, +10% gate and prior predictions
are unchanged. Begin a new A/A before attempting the speed sweep.
