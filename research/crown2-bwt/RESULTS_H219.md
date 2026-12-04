# H2.19 — adjacent CDF interval load

| Reader | DEV-2 archive bytes | D, MB/s |
|---|---:|---:|
| H2.17 | 12,056,427 | 79.103 |
| H2.19 | 12,056,427 | 79.397 |
| bsc 0e0 | 12,266,900 | 87.860 |

D increased by 0.372%, with five of five paired rounds faster. The gain is below the registered 1% promotion gate and below the expected +1–5% interval. H2.17 remains the accepted reader. The exact ratio to bsc was `5568672110507077/6162244376336272` (0.90367596129284). [Forecast before code](CALIBRATION_H219.md) at `7f6debd`. Candidate at `50d385d`.

All archives remained byte-identical to H2.12 and H2.15. Restored source, restored BWT, corruption and truncation checks passed. The scalar CDF reference and both SIMD update paths agreed across 65,536 adaptive cases. The run used ace-core CPU0 under OVH-BENCH with A/A of 0.1976% and five alternating rounds. Native evidence manifest SHA-256 `f8a63a934dba5c623ffaa689534d405ff75f65d6034700942ad1358332b2abcf`.
