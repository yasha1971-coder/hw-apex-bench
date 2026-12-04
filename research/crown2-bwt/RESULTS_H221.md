# H2.21 — branch-free binary interval and adaptation

| Reader | DEV-2 archive bytes | D, MB/s |
|---|---:|---:|
| H2.17 | 12,056,427 | 78.754 |
| H2.21 | 12,056,427 | 84.631 |
| bsc 0e0 | 12,266,900 | 85.826 |

Advance H2.21. D gained 7.463%, faster in all five pairs, above the registered 0–3.5% interval. The exact ratio to bsc was `1973315536291596/2001170634778139` (0.98608059802475). Parity remains unmet. [Forecast before code](CALIBRATION_H221.md) at `f3fab4f`. Candidate at `4bd5ab0`.

All archives remained byte-identical to H2.12 and H2.17. Restored source, restored BWT, corruption and truncation checks passed. The direct transition test matched decoded bit, probability, state and cursor in all 16,773,120 valid probability/slot combinations at one normalized state high word. The four-lane comparison with H2.20 used ace-core CPU0 under OVH-BENCH with A/A of 0.5191% and five alternating rounds.

Native evidence manifest SHA-256 `4c2d352dcef987ac9e878d03fe3f4a8ce570142341b3fff59afd4c1f6cb52d17`.
