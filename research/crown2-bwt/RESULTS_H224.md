# H2.24 — compiler scheduling and code size

| Reader | DEV-2 archive bytes | D, MB/s | D / bsc |
|---|---:|---:|---:|
| H2.21 | 12,056,427 | 84.975 | 0.97280 |
| H2.24 -O3 -mtune=znver3 | 12,056,427 | 84.594 | 0.96843 |
| H2.24 -O2 -mtune=znver3 | 12,056,427 | 86.434 | 0.98950 |
| bsc 0e0 | 12,266,900 | 87.351 | 1.00000 |

Advance the -O2 build. It gained 1.717% over H2.21, faster in five of five paired rounds. The exact ratio to bsc was `3877714274284609/3918862011642970` (0.9895000800650519). The -O3 tuning lost 0.449% and won one pair. [Forecast before code](CALIBRATION_H224.md) at `913a8e8`. Build recipe at `fe22d96`.

All archives remained byte-identical to H2.12 and H2.21, with exact restored source and damage rejection. The accepted recipe sets -O2 and -mtune=znver3 only for entropy_qf.cpp. Source, ISA, shared bsc and all other objects match the accepted build. The five-lane series also included H2.25. It ran under OVH-BENCH on ace-core CPU0 after the waiting attempts, with A/A of 0.2203% and five alternating rounds.

Native evidence manifest SHA-256 `1dfff8a8e7f1d3b0b71a89b6943a3757cf8d47964955aec95fdb5ed63265e2e6`, including the retained waiting attempts.
