# BLARIS-HAB — preregistration, 2026-12-06

Measure one BLARIS random-access profile at the ENC-RA-1 workload size. The input is the exact dickens member of the Silesia reference TAR, 10,192,446 B, SHA-256 `b24c37886142e11d0ee687db6ab06f936207aa7f2ea1fd1d9a36763c7a507e6a`. Use the same ace-core EPYC 4344P, CPU0, original native worker, deterministic 200-request trace, 16 KiB regions, resident archive bytes and nearest-rank p50/p99. This establishes the result for that workload and hardware. [Ihor Lukianov, blaris](https://arxiv.org/abs/2611.22900)

Use BLARIS v3.0.0 at `2ab47fe837fdf1793019a933227a837decae7ef4`, Apache-2.0 option of the dual license, stock CLI and C API at recommended level 4, safe mode enabled. This preset uses 256 B checkpoint spread and an 8-hop bound in the encoder. Charge the complete native BLARIS stream including its internal checkpoints. The resident adapter uses upstream `blaris_init` and `blaris_decompress` and retains the returned checkpoint across region requests, as in the upstream example. [Pinned source](https://github.com/lis05/blaris/tree/2ab47fe837fdf1793019a933227a837decae7ef4)

Compare against the same ENC-RA-1 LZHB3 pin `09473e216ad8dc32f970e73c0e81caa4d6fe65bc`, suffix-array parser, maximum height 8, `.lzp`, resident PhrasePos index. The zstd-seekable baseline is 1.5.7 level 3, 16 KiB frames, source `f8745da6ff1ad1e7bab384bd1f9d742439278e99`. The two prior reference archive lengths are 7,690,560 and 4,601,533 B. Reproduce the two archive SHA-256 values before comparisons.

## Forecasts recorded before timing

- P1 (55%) predicts that the BLARIS archive lands between 4,601,533 and 7,690,560 B on dickens.
- P2 (80%) predicts that BLARIS 16 KiB p99 is at least 2× zstd-seekable p99. BLARIS targets very small slices and may traverse many tokens on a 16 KiB request.
- P3 (65%) predicts that BLARIS p99 is below LZHB3 p99. BLARIS offers a contiguous range API, while the reference LZHB3 adapter looks up individual bytes.

Gate every adapter through the standard native reader qualification, then round-trip the exact dickens archive and check native worker bytes on all measured requests. Reuse ENC-RA-1's additional untimed 250 ms process-CPU warmup before each observation group. A/A uses two identical stock zstd-seekable region sequences and two stock zstd full-decode controls. Require spread below 5% for region p50 and full-decode median and retain p99 for both sequences. Five full-decode observations remain in the native worker controls. Open time is outside the region sample. Compare region statistics before display rounding.

Run the measured groups under OVH-BENCH flock with one pinned core. Apply CROWN-1 admission. Up to five minutes require load1 ≤1.0 at both boundaries. Over five minutes require start load1 <0.3 and no foreign process above 10% CPU in the two boundary top samples. Preserve every failed attempt and pause if the gate or byte check prevents an accepted comparison. Report the archive bytes and p50/p99 on the frozen workload. Keep the report and issue draft local.

The first A/A gave 0.125% spread in region p50 and 6.931% in full decode. Its two full-decode medians were 10.082 and 10.780 ms for five samples each. The failed control is retained. Start the retry in a quieter window and record CPU0 frequency at the boundaries. Keep the same warmup, sample counts, thresholds and workloads.
