# H2.27 — adjacent CDF load on the accepted tuned build

| Reader | DEV-2 archive bytes | D, MB/s | D / bsc |
|---|---:|---:|---:|
| Accepted H2.24 | 12,056,427 | 86.392 | 0.99087 |
| H2.27 | 12,056,427 | 86.612 | 0.99340 |
| bsc 0e0 | 12,266,900 | 87.188 | 1.00000 |

H2.27 gained 0.255%, faster in all five pairs, inside the expected +0.2–1.5% interval. It remains below the 1% promotion gate and below parity. The exact ratio to bsc was `1022362922837201/1029151978285280`. Keep H2.24. Across its independent accepted comparisons H2.24 reached 0.98950×, 0.99410× and 0.99087× paired bsc. [Forecast before code](CALIBRATION_H227.md) at `1d9cfff`. Candidate at `8664c39`.

All archives remained byte-identical to H2.12 and H2.24, with exact restored source and damage rejection. The adaptive CDF check passed 65,536 cases. The native run used the same compiler, tuning, host, CPU0 and OVH-BENCH method. A/A was 0.0081%, followed by five alternating paired rounds. Native evidence manifest SHA-256 `651a4b7348f45f1f686a5f7f7ff038660cf12c0fdd04c56931c2c782ea01bc19`.
