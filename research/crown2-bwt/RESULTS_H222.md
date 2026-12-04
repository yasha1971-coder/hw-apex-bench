# H2.22 — profile-guided build of accepted H2.21

| Reader | DEV-2 archive bytes | D, MB/s |
|---|---:|---:|
| H2.21 | 12,056,427 | 85.503 |
| H2.22 | 12,056,427 | 85.946 |
| bsc 0e0 | 12,266,900 | 87.751 |

D increased by 0.517%, with five of five paired rounds faster. The five pieces omitted from training gained 0.619%. Both gains are below the forecast interval, and the aggregate gain is below the 1% promotion gate. Keep H2.21. The exact ratio to bsc was `169299134605073/172855913747090` (0.9794234454296946). This first series did not pass parity, so the registered confirmation was not triggered. [Forecast before code](CALIBRATION_H222.md) at `644eae7`. Build recipe at `17b9b07`.

The same H2.20 single-TU recipe trained H2.21 on verified d2_text_en and d2_x86. All seven exact archives, restores and negative controls passed. The run used ace-core CPU0 under OVH-BENCH with A/A of 0.2768% and five alternating rounds. Native evidence manifest SHA-256 `dbfa89dc3507085fe74115056c8109945a3657853294ca442768563a1448008c`.
