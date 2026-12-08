# FAST-2 step 4 preregistration

**Decision.** Keep the silesia fast 7 archive bit identical. Test a short-copy
decoder prototype against the stock fast 7 and stock misa77 3 in one run.
Reject an improvement below +5% against same-run stock. Success additionally
requires at most 25 retired instructions per decoded fast 7 token and
D at least that of same-run misa77 3, all judged before rounding.

**Prediction.** +5% D has 30% probability, <=25 instructions/token has 5%,
and matching misa77 3 has 10%. My central range is 38–47 instructions/token.
The stock path already starts most copies at 32 bytes and conditionally
expands them. Removing length-dependent work on short tokens still leaves
two stream cursors, distance validation, and the long-token path. Step 3
measured 46.92 instructions/token for stock fast 7 versus misa77's 19.44.

**Prototype.** On a guarded direct run, use 16-byte copies for literal
lengths up to 16 and 32-byte copies for lengths 17–32. Use one 32-byte
load/store for matches up to 32 bytes. Fast v3 distances start at 64,
which proves the 32-byte source and destination ranges do not overlap.
Long direct copies and escaped lengths keep the stock behavior. Leave
160 output bytes and 32 literal bytes as a conservative tail, with
stock handling at the boundary. Retain the stock block, cursor, and
distance validation. AVX2 only. Read misa77 for the design idea and use
ACEAPEX's existing copy and format helpers in the isolated prototype.

**Diagnostics.** Count command eligibility on the frozen fast 7 archive.
Measure decode-only user-mode instructions and cycles per token (7,269,251
fast 7 and 13,003,383 misa77 tokens per full decode), plus throughput
and instruction/cycle rates per output byte.

**Arbiter.** Reuse step 3's silesia and stock archive SHA-256 values,
compiled stock libraries, and per-process benchmark buffers with verified
2 MiB alignment and transparent huge-page backing for archive and output.
Ace-core CPU0, one thread, full output, OVH-BENCH, load1 <0.30 at both
boundaries, 250 ms warmup minimum, >=1 s timed window, and byte equality
before and after. Five alternating stock A/A pairs (<=2% difference) before
five rotated/reversed comparative observations per configuration.
Collect a decode-only PMU observation per case and preserve all attempts.
