# H2.19 — adjacent CDF interval load

Start from H2.17 with its accepted inverse workspace policy. H2.17 delivered 78.997 MB/s vs 87.763 for bsc. Parity needs +11.10% in that series. Keep the 12,056,427 B H2.12 bitstream on the full DEV-2 roster.

The exact H2.15 profile assigns 5.162 cycles per original byte to CDF lookup and 2.632 to update. The current representation stores C1..C8, so the hot interval lookup fetches two 16-bit boundaries and supplies a conditional zero for the first interval. The paired build still uses this model after H2.17.

Store C0..C7 in the same 16 bytes, with C0 fixed at zero. Read both interval boundaries with one 32-bit load for exponents 0–6. Handle exponent 7 with its fixed upper endpoint of 4096. Exclude the always-true zero endpoint when counting preceding boundaries. Move the increment targets to the corresponding vector lanes, preserving every update to C1..C7 and keeping the length-one path. Keep rank, model semantics, normalization, framing and inverse BWT. Verify boundary updates and reconstructed intervals against a reference model and reproduce all seven archive hashes.

Forecast before code. The expected D change is +1–5% over H2.17, centered at +2.5%, with 45% probability for this interval and 2% for parity with same-run bsc. A longer dependency around the final interval branch can offset the smaller load count. Probability of exact archive identity is 99%.

Verify archive SHA-256, full restoration and damage rejection before timing. Use the same ace-core CPU0 protocol under OVH-BENCH with A/A <2%, warmup ≥250 ms, measurement ≥1 s per observation, and five alternating rounds against H2.17 and bsc. Promote a change if the complete score improves by at least 1% and is higher in at least four of five paired rounds. Score parity using the exact same-run ratio. No Silesia.
