# H2.14 — throughput at the H2.12 bitstream

| Reader | DEV-2 archive bytes | D, MB/s |
|---|---:|---:|
| H2.13 | 12,056,427 | 68.419 |
| H2.14 | 12,056,427 | 70.777 |
| bsc 0e0 | 12,266,900 | 87.983 |

Speed HIT. The exact ratio to the paired bsc is `32723678260632293/40678765899390624` (0.8044412738962294), above the 0.8 gate. H2.14 gained 3.4477% over H2.13, inside the registered +2–6% interval. The speed margin at the gate was 0.391 MB/s. [Forecast before code](CALIBRATION_H214.md) at `774e6a4`. Decoder change at `51cea84`.

The accepted H2.13 profile put 11.78% of sampled cycles in CDF lookup and update and 5.82% in QF MTF. The candidate reuses the CDF comparison and replaces the short-rank list shift with a 16-byte shuffle. All seven candidate archives were identical to the H2.12 bitstream, with exact restored input and BWT SHA-256. Corruption and truncation checks passed.

The native run used the locked DEV-2 roster, one decoder thread pinned to ace-core CPU0, and OVH-BENCH. Stock bsc A/A passed at 0.1421% with a 2% gate. Reported D sums per-input median times from five alternating rounds, with a warmup of at least 250 ms and at least 1 s of timing per observation.

| Evidence | SHA-256 |
|---|---|
| Accepted H2.13 profile summary | `a9c70bc946525f539b591491bed08fdf877187bcfd3d68e49205d015fdd1e85a` |
| H2.13 profile evidence manifest | `f49c5bae3c85c0dbd71962a1fec84c22ac7d7cda19e174bc2b37d5bef0fa1d37` |
| H2.14 native evidence manifest | `2dde39bcb2c7f42e01ab3a00cc2daa594dca7bd99d0abeb14a2b5705ac8ce54a` |

## Independent repeat

The same binaries and seven locked archives reproduced the 0.8× gate with five new paired rounds. D was 68.422 MB/s for H2.13, 70.732 for H2.14 and 87.582 for bsc 0e0. H2.14 gained 3.377% over H2.13. Its exact ratio to bsc was `329833739567871/408408487371188` (0.8076074561792758) and the margin at the gate was 0.666 MB/s. A/A passed at 0.0960% and all 21 archive verification checks passed. The repeat evidence manifest SHA-256 is `239e644c979ef3a88d5c10d71377b5deb2ccfd1a989b0268c48477af983a4fe1`.
