# H2.28 — peel the final categorical run

| DEV-2 reader | D, MB/s |
| --- | ---: |
| H2.24 | 86.708 |
| H2.28 | 82.915 |
| bsc 0e0 | 87.620 |

A/A 0.3247%. H2.28 reached 0.946294× bsc and lost 4.37% against H2.24, missing the speed gate. The seven archives stayed byte-identical at 12,056,427 B in total. A separate local Intel paired control also showed a 2.07% loss against the same-tuning H2.24 control. [Protocol](CALIBRATION_H228.md) · [Source variant](history/H228.patch)
