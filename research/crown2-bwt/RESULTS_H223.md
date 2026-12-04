# H2.23 — stage categorical runs across two existing lanes

| Reader | DEV-2 archive bytes | D, MB/s |
|---|---:|---:|
| H2.21 | 12,056,427 | 85.389 |
| H2.23 | 12,056,427 | 83.872 |
| bsc 0e0 | 12,266,900 | 87.343 |

Speed MISS. The two-lane schedule lost 1.777%, slower in all five pairs. The exact ratio to bsc was `27137055539724/28260395085893` (0.9602503948456917). H2.21 remains accepted. [Forecast before code](CALIBRATION_H223.md) at `a8ae979`. Candidate at `8c31a99`.

All archives remained byte-identical to H2.12 and H2.21, with exact restored source and BWT. Both short and multi-chunk fixtures and damage controls passed. The run used ace-core CPU0 under OVH-BENCH with A/A of 0.0583% and five alternating rounds. Native evidence manifest SHA-256 `6dcc97d7d63bb5a429ec00aab85c69460d533bba98eb977aefb1466a58a2cba1`.
