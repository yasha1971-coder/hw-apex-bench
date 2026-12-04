# H2.21 — branch-free binary interval and adaptation

Start independently from H2.17 at 78.997 MB/s vs 87.763 for bsc. H2.15 sampled around 1.32 cycles/B at the binary frequency selection and 0.94 at binary start selection, with more cycles in the adjacent comparison and update. The H2.17 inverse wrapper leaves that path unchanged. Preserve all seven DEV-2 archive identities.

Only the categorical binary suffix path changes. Use the decoded-bit mask for interval frequency and start, and compute the exact probability update as floor(31·(p+bit)/32)+128·bit, clamped to 1..4095. This is equivalent to the two rounded original update steps. The categorical frequency, residue and probability must match for every valid p and rANS slot. Retain the checked refill, categorical exponent path, other entropy variants, input bounds, serialization and source size.

Forecast before code. The expected D change is 0–3.5% vs H2.17, centered at +1.5%, with 50% probability for this interval and less than 1% for parity with same-run bsc. Replacing conditional moves can trade a misprediction for a longer data dependency, so this is a small test. Exact archive identity has probability 99%.

Verify archive SHA-256, full restoration and damage rejection before timing. Use the same ace-core CPU0 protocol under OVH-BENCH with A/A <2%, warmup ≥250 ms, measurement ≥1 s per observation, and five alternating rounds against H2.17 and bsc. Promote a change if the complete score improves by at least 1% and is higher in at least four of five paired rounds. Score parity using the exact same-run ratio. No Silesia.
