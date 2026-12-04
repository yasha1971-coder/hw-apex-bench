# H2.32 generic — Silesia archive-size result

H2.32 stored **1.0% fewer bytes** than bsc 0e0 on the verified Silesia TAR. Both archives passed byte-exact full restoration and damage rejection. The input was 211,947,520 B, SHA-256 `a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2`.

bsc used one complete input block. H2.32 used 26 consecutive frames, with up to 8 MiB of input per frame. The matched-block decode comparison on DEV-2 and HOLD-2 measured **D ≈1.005×** bsc. [Matched-block results](RESULTS_H232_RELEASE.md) · [Silesia protocol](CALIBRATION_H232_SILESIA.md) · [Integration plan](INTEGRATION_H232.md)
