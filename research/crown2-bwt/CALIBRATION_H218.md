# H2.18 — inline copy for long categorical ranks

Start independently from accepted H2.15, which delivered 74.489 MB/s vs bsc at 88.129 MB/s. Keep all seven DEV-2 archive identities and 12,056,427 B of H2.12 bitstream.

The H2.15 profile assigns 5.533 cycles per original byte to QF list updates, including 2.660 to the scalar-source long-rank shift. The optimized local categorical reader calls memmove for that shift. Untimed counting on the same archives found 1,971,174 ranks in 16–31, 1,336,451 in 32–63, 1,016,722 in 64–127 and 1,005,651 in 128–255, out of 14,445,023 nonzero ranks. Profile summary SHA-256 `9ea167c8319980b23e6ab0a66ad00dd40706684e3d2265aacb4bc0d2fad6ed89`.

Replace only the categorical shift for rank 16 and up. Use two overlapping 16-byte copies for 16–31 and 32-byte copies with one overlapping tail for 32–255. Load the final vector before overwriting the list. All copies read exactly within the first rank+1 bytes and write only the first rank bytes, then the original head is placed at rank. Preserve the existing short-range shuffle, bounds, other codec variants, and serialization. Check every possible rank against the reference update.

Forecast before code. The expected D change is +0.5–4% vs H2.15, centered at +2%, with 50% probability for this interval and less than 1% for parity with same-run bsc. Exact archive identity has probability 99%. The optimized library copy is already fast, and eliminating all samples on the targeted source line would recover only about four percent.

Verify archive SHA-256, full restoration and damage rejection before timing. Use the same ace-core CPU0 protocol under OVH-BENCH with A/A <2%, warmup ≥250 ms, measurement ≥1 s per observation, and five alternating rounds against H2.15 and bsc. Promote a change if the complete score improves by at least 1% and is higher in at least four of five paired rounds. Score parity using the exact same-run ratio. No Silesia.
