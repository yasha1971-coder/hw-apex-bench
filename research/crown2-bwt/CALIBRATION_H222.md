# H2.22 — profile-guided build of accepted H2.21

H2.21 gained 7.463% over H2.17 in the four-lane paired comparison and delivered 84.631 MB/s vs bsc at 85.826 MB/s. Earlier bsc series on the same host ranged around 87.6–88.1 MB/s, so parity requires about +1.4% to +4.1% over the observed H2.21 speed depending on the paired bsc. H2.20's independent profile-build gain over H2.17 was 4.931% overall and 5.714% on the five withheld pieces.

Use the H2.21 source including H2.17's inverse wrapper and retrain the H2.20 single-TU GCC recipe on H2.21. Keep the same two training pieces, compiler, ISA, byte identities, other translation units, and uninstrumented timing executable. Score the same five withheld pieces separately. The source change and profile feedback may overlap in the same hot binary path, so the gains are not assumed to compose.

Forecast before code. The expected D change is +2–7% vs H2.21, centered at +4.5%, with 50% probability for this interval and 60% for parity with same-run bsc. Exact archive identity has probability 99%.

Verify archive SHA-256, full restoration and damage rejection before timing. Use the same ace-core CPU0 protocol under OVH-BENCH with A/A <2%, warmup ≥250 ms, measurement ≥1 s per observation, and five alternating rounds against H2.21 and bsc. Promote a change if aggregate D improves at least 1%, at least four of five pairs are faster, and withheld-piece D also improves. Score parity using the exact same-run ratio. Any parity pass must repeat with the same binaries and new paired observations before it is called confirmed. No Silesia.
