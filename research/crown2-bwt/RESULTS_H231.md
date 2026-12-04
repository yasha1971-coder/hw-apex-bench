# H2.31 — independent CRC32C chains

| DEV-2 series | H2.24 D, MB/s | H2.31 D, MB/s | bsc D, MB/s | A/A |
| --- | ---: | ---: | ---: | ---: |
| First | 86.736 | 87.043 | 87.481 | 0.0453% |
| Confirmation | 86.586 | 86.859 | 87.045 | 0.1579% |

The CRC-only lane gained about 0.35% and 0.32% over its paired H2.24 controls and stayed below bsc in both series. All 8,736 equivalence checks and the standard CRC32C test vector passed. The accepted H2.32 combines these independent chains with the H2.30 CDF change. [Protocol](CALIBRATION_H231.md) · [Source variant](history/H231.patch) · [Combination](RESULTS_H232.md)
