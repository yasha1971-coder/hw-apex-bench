# H2.32 generic — DEV-2 and HOLD-2

| Data and series | H2.32 generic bytes | bsc 0e0 bytes | H2.32 D, MB/s | bsc D, MB/s | D / bsc | Paired wins |
|---|---:|---:|---:|---:|---:|---:|
| DEV-2 first | 12,056,427 | 12,266,900 | 88.200 | 87.700 | 1.00570322× | 5/5 |
| DEV-2 confirmation | 12,056,427 | 12,266,900 | 87.895 | 87.561 | 1.00381583× | 4/5 |
| HOLD-2 | 10,702,307 | 10,871,782 | 103.738 | 102.996 | 1.00720333× | 5/5 |

Both DEV-2 comparisons pass exact D parity on the same portable binary, with the original seven archives byte-identical to H2.24. HOLD-2 saved 169,475 B (1.559%) and decoded 0.720% faster in the measured series. These outcomes fall within the preregistered intervals. The forecast and selection rule were committed at `5ff5668` before either experiment.

HOLD-2 was encoded with both V3 and QFCdf using the existing filter search. The predeclared smaller-frame rule selected QFCdf on all six inputs. `h2_x86_gdb` accounted for 290,138 B of savings. The other five pieces together cost 120,663 B more than bsc. This result is an aggregate over the locked corpus. HOLD-2 results are scoped to CROWN-2.

The generic binary uses GCC 11.4, `-march=x86-64-v3` and `-O2 -mtune=generic` on the entropy TU. The same ELF and pinned bsc DSO served all three runs. Relinking with the tuned object reproduced the previously confirmed H2.32 ELF byte-for-byte before the generic runs. Each series used ace-core CPU0 under OVH-BENCH, A/A, warmup of at least 250 ms, timed batches of at least 1 s and five paired rounds. A/A spreads were 0.01610%, 0.06455% and 0.23292%. Input/archive SHA-256, full restoration and damage rejection passed for each reader.

| Series | Exact D / bsc |
|---|---:|
| DEV-2 first | `30125672205673187/29954833054903866` |
| DEV-2 confirmation | `30173596717970563/30058897088284530` |
| HOLD-2 | `2638919003928025/2620045956898854` |

Portable binary SHA-256 `d358c53cc7d4f08ebf9dbad5b75797fe2c634b3a3100843683a728206e626b23`. The private manifest SHA-256 is `37ba82785e57df57a55ffe975e7888101b39bc497c53c6b61391e150f5f473` for 1,139 verified files.
