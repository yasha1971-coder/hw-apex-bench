# CROWN-2 H2.13 — DEV-2

| Reader | Archive, B | Median D, MB/s |
|---|---:|---:|
| H2.12 | 12,056,427 | 63.589 |
| H2.13 | 12,056,427 | 68.189 |
| bsc 0e0 | 12,266,900 | 88.242 |

H2.13 gained 7.23% over the paired H2.12, inside the registered 5–12% band. The unrounded ratio to bsc was 0.7727444369253967. The 0.8× gate is MISS, requiring 70.594 MB/s in this series. The archives were byte-identical to H2.12. All seven restored the expected DEV-2 inputs and passed the corruption and truncation checks.

The H2.12 profile assigned 19.56% of sampled cycles to rANS transitions and 13.21% to CDF lookup. H2.13 keeps the same model and bitstream, reuses loaded CDF bounds, shortens the unit-run path, and unrolls renormalization. Registered forecast at `37d88c6`. Implementation at `3ee87f3`. Diff.

On ace-core CPU0 under OVH-BENCH, A/A was 0.5058% against the 2% gate. The median comes from five alternating rounds. Each observation warmed up for at least 250 ms and measured for at least 1 s. Timing result · A/A · Evidence manifest · Profile.
