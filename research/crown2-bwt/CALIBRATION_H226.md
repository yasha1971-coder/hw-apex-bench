# H2.26 — profile feedback with accepted -O2 Zen tuning

The accepted H2.24 -O2 -mtune=znver3 build ran at 86.434 MB/s vs bsc at 87.351 MB/s, so parity needed +1.06% in that series. The H2.20 single-TU profile build gained 4.93% on H2.17 and 0.52% when retested on H2.21 at the original optimization level. H2.24's slower -O3 tuning indicates that code size and compiler choices matter for the H2.15 hot-loop profile. Interactions between these settings remain unmeasured.

Use the accepted H2.24 input, inverse wrapper, GCC version, x86-64-v3 ISA, and -O2 -mtune=znver3 for entropy_qf.cpp. Add profile feedback to only that translation unit, trained with untimed verification on the same d2_text_en and d2_x86 archives as H2.20. Score five withheld pieces separately. Preserve all byte identities, other objects, bsc shared binary and the noninstrumented timing recipe.

Forecast before code. The expected D change is +0.5–4% vs H2.24, centered at +2%, with 45% probability for this interval and 50% for parity with same-run bsc. The profile flags may change optimization decisions that already made -O2 faster, so the sign is uncertain. Archive identity probability is 99%.

Verify archive SHA-256, full restoration and damage rejection before timing. Use the same ace-core CPU0 protocol under OVH-BENCH with A/A <2%, warmup ≥250 ms, measurement ≥1 s per observation, and five alternating rounds against H2.24 and bsc. Promote a change if aggregate D improves at least 1%, at least four of five pairs are faster, and withheld-piece D also improves. Any exact parity pass needs a fresh confirmation on the same binaries. No Silesia.

## Load interruption

The first series stopped in round three on d2_table_db after three LOADED attempts. The last boundary load1 was 2.65. The subsequent host snapshot showed load1 5.02 and an unrelated chrome-headless process around 956% CPU. Keep the partial receipts out of the speed result. Start one fresh series at the next quiet admission with identical binaries, archives, A/A, load gates, forecasts and scoring.
