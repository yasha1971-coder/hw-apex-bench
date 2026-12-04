# H2.26 — profile feedback with accepted -O2 Zen tuning

| Reader | DEV-2 archive bytes | D, MB/s | D / bsc |
|---|---:|---:|---:|
| Accepted H2.24 | 12,056,427 | 86.604 | 0.99410 |
| H2.26 | 12,056,427 | 86.083 | 0.98811 |
| bsc 0e0 | 12,266,900 | 87.119 | 1.00000 |

Speed MISS. The profile build lost 0.602% over all seven pieces and 1.032% on the five withheld pieces. It lost all five pairs. The exact ratio to bsc was `176729471234686/178856651163145`. The accepted H2.24 reference was 0.514 MB/s short of bsc, with exact ratio `972012091790773/977785268381828`. [Forecast before code](CALIBRATION_H226.md) at `2b5fce7`. Build recipe at `53e37df`.

The first series stopped on foreign load and has no speed verdict. A clean same-binary series under OVH-BENCH confirmed archive identity, restoration and negative controls and passed A/A at 0.0087%. The five fresh alternating rounds alone are scored. Rejected-series manifest SHA-256 `348e668d659c7ac3f4b9da667ae39406f6d7275b30cdc7937cd469ac460b29f6`. Full manifest SHA-256 `b689186cdcde87e3e793ba6979e9928d68bd1e48cd7f9e0bf4eddcbd9df565b1`.
