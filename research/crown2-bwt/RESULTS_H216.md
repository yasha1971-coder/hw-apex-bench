# H2.16 — bounded categorical rANS hot loop

| Reader | DEV-2 archive bytes | D, MB/s |
|---|---:|---:|
| H2.15 | 12,056,427 | 74.424 |
| H2.16 | 12,056,427 | 73.939 |
| bsc 0e0 | 12,266,900 | 87.901 |

Speed MISS. H2.16 was 0.651% slower than H2.15 and slower in all five aggregate paired rounds. The exact ratio to bsc was `753932622773385/896297757077092` (0.8411631255577694). The +3–10% forecast and the parity gate both missed. Keep H2.15 as the accepted reader. [Forecast before code](CALIBRATION_H216.md) at `2407615`. Candidate at `35537c3`.

The accepted H2.15 profile estimated 16.164 cycles/B in rANS state and 4.182 in QF run control. H2.16 moved the input check to the run boundary when at least 22 bytes remained after the first-appearance phase. The new path covered 9,814,972 of 14,445,024 categorical runs (67.95%) in an untimed count. First-appearance checking accounted for 4,625,063 runs, with 4,969 near the input boundary and 20 terminal runs. The benchmark measures the combined effect of the new guard, state update, and scheduling.

All seven archives matched H2.12 and H2.15 byte-for-byte, with identical restored input and BWT SHA-256. Corruption and truncation checks passed. The direct transition check matched final state and input consumption for 110,592 cases, including 225 two-byte refills. Both decoders ran on ace-core CPU0 under OVH-BENCH. A/A passed at 0.0113% against the 2% gate. Five alternating rounds warmed up for at least 250 ms and measured for at least 1 s per observation.

| Evidence | SHA-256 |
|---|---|
| H2.15 profile summary | `9ea167c8319980b23e6ab0a66ad00dd40706684e3d2265aacb4bc0d2fad6ed89` |
| H2.15 profile evidence manifest | `7cecd98c813b8bb48a891898a6ee2060e57220fac8a5d40d9c54e0f31838b329` |
| H2.16 native evidence manifest | `63dec8129540ce551ca48cfe6053f8655d828655855dd6192f305aced54ce846` |
