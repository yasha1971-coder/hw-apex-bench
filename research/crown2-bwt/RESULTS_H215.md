# H2.15 — parity at the H2.12 bitstream

| Reader | DEV-2 archive bytes | D, MB/s |
|---|---:|---:|
| H2.14 | 12,056,427 | 70.813 |
| H2.15 | 12,056,427 | 74.489 |
| bsc 0e0 | 12,266,900 | 88.129 |

Parity MISS. The exact H2.15 ratio to bsc was `3843476306886975/4547297571773872` (0.8452220788769843). H2.15 gained 5.191% over H2.14 and was faster in all five paired rounds. This is inside the registered +3–12% interval. Parity in this series would require another 18.31% over H2.15. [Forecast before code](CALIBRATION_H215.md) at `393b788`. Decoder change at `f24313c`.

The H2.14 profile estimated 15.142 cycles/B for rANS state and 5.850 for QF run control out of 72.483 cycles/B total. H2.15 combines a masked single-byte refill with counted categorical chunks. This comparison measures their combined change. The categorical alphabet initialization also fills bytes used only by the short-rank shuffle. The H2.14 confirmation used its original executable.

All seven archives matched H2.12 byte-for-byte, with identical restored input and BWT SHA-256. All native verification and local corruption and truncation checks passed. Measurements used the locked DEV-2 inputs on ace-core CPU0 under OVH-BENCH. A/A passed at 0.0048% against the 2% gate. Five alternating rounds warmed up for at least 250 ms and measured for at least 1 s per observation.

| Evidence | SHA-256 |
|---|---|
| H2.14 profile summary | `970bcadcc708bbf961575199549f7bc50ffbf3f69c60c117c3260fdaa219a68c` |
| H2.14 profile evidence manifest | `bfa81e6ad83654fca7ea747d8b87f01ec37dfeb338f989f4ec4f3680c6b760a1` |
| H2.15 native evidence manifest | `9cf54470001e14ad54e01bc69a738629bf839c1822aca9528359303614e86f94` |
