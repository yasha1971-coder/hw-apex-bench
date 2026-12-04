# H2.32 — confirmed bsc parity on the H2.24 bitstream

| ace-core series | H2.24 D, MB/s | H2.31 CRC only D, MB/s | H2.32 D, MB/s | bsc 0e0 D, MB/s | H2.32 / bsc | Paired wins vs bsc |
|---|---:|---:|---:|---:|---:|---:|
| First | 86.736 | 87.043 | 87.932 | 87.481 | 1.00514945× | 5/5 |
| Confirmation | 86.586 | 86.859 | 87.319 | 87.045 | 1.00314811× | 4/5 |

Exact ratios are `2649225673629821/2635653515382050` and `512021416172266/510414573700975`. Both series pass the pre-registered parity criterion with identical binaries. D gained 1.379% and 0.846% over H2.24, inside the registered +0.8–2.2% interval. Forecast `59f0a84` preceded the combination at `d6e74c3`. The retained candidate combines adjacent CDF endpoint loads and population count with three independent CRC32C chains. The CRC test passed 8,736 serial comparisons and the standard known vector.

All seven DEV-2 archive hashes match the frozen H2.12 and H2.24 packets, totaling 12,056,427 B. All 28 verification controls in each series passed byte-for-byte reconstruction, archive re-encode and damage rejection. The same bsc 0e0 baseline used 12,266,900 B. Each ace-core series used CPU0 and the OVH-BENCH lock, warmup of at least 250 ms, measurements of at least 1 s and five alternating rounds. A/A was 0.0453% and 0.1579%, respectively. Silesia was outside this experiment.

| Intel i7-1355U, WSL2 vCPU 2 | generic, MB/s | znver3, MB/s | znver3 / generic | A/A |
|---|---:|---:|---:|---:|
| H2.24 first | 58.243 | 58.108 | 0.99769× | 0.3242% |
| H2.24 repeat | 57.110 | 57.740 | 1.01103× | 0.5938% |
| H2.32 | 59.406 | 59.593 | 1.00315× | 0.2257% |

The Intel comparison uses matching GCC 11.4, `-O2`, `-march=x86-64-v3` and matching link objects apart from the two entropy variants. The timing probe uses an explicit Intel admission condition, common to both builds. H2.32 with `znver3` won four of five paired rounds on this Intel host, with a 0.315% aggregate gain. The check concerns this i7 configuration. Use `generic` as the portable setting across other machines.

The private native manifest SHA-256 is `535bcb4d577451ec2e41473f86a189fecdc4f705a0180379ef47624727e317b4` for 1,284 verified files. The AMD H2.32 binary SHA-256 is `d97d0327bd8a4fd41f0f446f0b61d6285c170136a065840ede257dc9a16d265a`.
