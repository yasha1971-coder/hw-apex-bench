# H2.17 — large pages for the libsais inverse workspace

| Reader | DEV-2 archive bytes | D, MB/s |
|---|---:|---:|
| H2.15 | 12,056,427 | 74.686 |
| H2.17 | 12,056,427 | 78.997 |
| bsc 0e0 | 12,266,900 | 87.763 |

Advance H2.17. D increased by 5.772%, faster in all five pairs, inside the registered +2–8% interval. The exact ratio to bsc was `31358324053933877/34838251254805275` (0.9001118863452882). Parity remains unmet. [Forecast before code](CALIBRATION_H217.md) at `925154d`. Candidate at `c0ed697`.

All archives remained byte-identical to H2.12 and H2.15. Restored source, restored BWT, corruption and truncation checks passed. Only the inverse workspace allocation requests transparent huge pages. The paired run measures the complete allocation, decode and release path, with no change to libsais or bsc. Per-page backing and the isolated TLB contribution were not measured in the timed series.

The run used ace-core CPU0 under OVH-BENCH. A/A passed at 0.0773%, followed by five alternating rounds with 250 ms minimum warmup and 1 s minimum observation. Native evidence manifest SHA-256 `1fb273a750b68e979680b19c6624abd5dc0c105a0ca445c781d59fc69465b8df`. Integrity and speed evidence are stored locally and on the authorized host.
