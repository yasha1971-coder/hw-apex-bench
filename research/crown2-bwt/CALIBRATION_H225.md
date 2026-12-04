# H2.25 — isolate the single-byte rANS state select

Start from H2.21, which ran at 85.389 MB/s against bsc at 87.343 in the H2.23 pair. The H2.15 profile assigns 6.306 cycles per original byte to the masked refill state expression. H2.16 also changed when input and alphabet checks run, plus reader scheduling, so its result did not isolate the state arithmetic. Test that difference alone on H2.21, whose binary suffix arithmetic is already mask-based.

Keep the accepted guard and existing fallback for the input boundary and two-byte refills. Inside the guarded categorical zero-or-one-byte path, precompute the one-byte next state and select it conditionally, instead of shifting by a variable count and masking the input byte. Use the same refill flag to advance the cursor. Keep every other decision and the accepted inverse workspace policy. Compare both exact state transitions across all frequency bins and representative valid states before full archive verification.

Forecast before code. The expected D change is +0.5–3.5% vs H2.21, centered at +1.5%, with 45% probability for this interval and 25% for parity with same-run bsc. The compiler's dependency chain may instead be unchanged or longer. Archive identity probability is 99%.

Verify archive SHA-256, full restoration and damage rejection before timing. Use the same ace-core CPU0 protocol under OVH-BENCH with A/A <2%, warmup ≥250 ms, measurement ≥1 s per observation, and five alternating rounds against H2.21 and bsc. Promote a change if aggregate D improves at least 1% and at least four of five pairs are faster. Any exact parity pass needs a fresh confirmation on the same binaries. No Silesia.
