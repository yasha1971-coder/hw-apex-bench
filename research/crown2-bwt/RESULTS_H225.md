# H2.25 — isolate the single-byte rANS state select

| Reader | DEV-2 archive bytes | D, MB/s |
|---|---:|---:|
| H2.21 | 12,056,427 | 84.975 |
| H2.25 | 12,056,427 | 82.932 |
| bsc 0e0 | 12,266,900 | 87.351 |

Speed MISS. H2.25 lost 2.404% against H2.21 and won none of the five pairs. Its exact ratio to bsc was `50410285565699917/53096272760563172` (0.9494128861553865). [Forecast before code](CALIBRATION_H225.md) at `13e825e`. Candidate at `45b865c`.

The 331,776 explicit state and refill cases agreed, including short buffers. All seven exact archives, restores and negative controls passed. The five-lane series with H2.24 ran on ace-core CPU0 under OVH-BENCH with A/A of 0.2203%. Native evidence manifest SHA-256 `1dfff8a8e7f1d3b0b71a89b6943a3757cf8d47964955aec95fdb5ed63265e2e6`.
