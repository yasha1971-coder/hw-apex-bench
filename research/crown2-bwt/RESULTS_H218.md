# H2.18 — inline copy for long categorical ranks

| Reader | DEV-2 archive bytes | D, MB/s |
|---|---:|---:|
| H2.15 | 12,056,427 | 73.632 |
| H2.18 | 12,056,427 | 73.198 |
| bsc 0e0 | 12,266,900 | 87.784 |

Speed MISS. The inline long-rank copy was 0.590% slower in aggregate and faster in two of five pairs. The exact ratio to bsc was `45754152682115/54871008591704` (0.8338493105270278). H2.18 stays separate from the accepted H2.17. [Forecast before code](CALIBRATION_H218.md) at `e4fd03b`. Candidate at `c8448ad`.

All archives remained byte-identical to H2.12 and H2.15. Restored source, restored BWT, corruption and truncation checks passed. The direct list-update check matched all 256 ranks for each of three initial alphabets. The run used ace-core CPU0 under OVH-BENCH with A/A of 0.0071% and five alternating rounds. Native evidence manifest SHA-256 `c891f06c1dbe6504f38373ea0a565db9bdd1532d524db1a471ca9699ef31b979`.
