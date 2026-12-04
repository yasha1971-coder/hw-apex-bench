# H2.29 — exact power-of-two rANS uniform transition

H2.28's loop peel lost 4.37% against the accepted H2.24, which delivered 86.708 MB/s with bsc at 87.620 MB/s in the same pair. H2.29 starts independently from H2.24. The saved categorical rank census has 5,329,998 ranks of 16 or larger out of 14,445,023 nonzero ranks. These take uniform suffixes. The older cycle profile identifies rANS arithmetic and refill as hot, and H2.21 successfully reduced work in the separate adaptive binary transition.

Only the categorical uniform transition changes. For shift `ScaleBits-q`, advance the high part of state with a shift, and use BMI2 BZHI to keep the specified low bits. The two components are disjoint. Reuse the exact existing renormalization and bounds. Keep the existing x86-64-v3 target, other entropy operations, encoder, inverse and 12,056,427 locked archive bytes. Check equivalence over every q and every slot for representative normalized high states, and require byte-identical archive re-encode, full restoration and damage rejection.

Forecast before code. The expected D change is +0.3–2.5% over H2.24, central +1.0%, with 45% probability for this interval and 40% for parity in the first accepted pair. The compiler may already generate similar arithmetic, and changed code placement can negate the gain. Archive identity probability is 99%.

Use the established ace-core CPU0 protocol and accepted -O2 -mtune=znver3 for the entropy TU. Observe A/A <2%, warmup ≥250 ms, ≥1 s per observation and five alternating rounds against H2.24 and bsc 0e0. Require exact D ≥ bsc in two independent paired series on identical binaries to claim parity. No Silesia.
