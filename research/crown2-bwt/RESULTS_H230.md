# H2.30 — direct categorical CDF lane count

| DEV-2 reader | D, MB/s |
| --- | ---: |
| H2.24 tuned | 86.824 |
| H2.24 generic | 87.173 |
| H2.30 | 87.470 |
| bsc 0e0 | 87.559 |

A/A 0.04225%. H2.30 gained 0.74% over tuned H2.24 and reached 0.998983× bsc, below the parity gate. The generic H2.24 control reached 0.995584× bsc. The seven archives were unchanged at 12,056,427 B. [Protocol](CALIBRATION_H230.md) · [Source variant](history/H230.patch)
