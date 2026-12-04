# H2.30 — count matched CDF bytes directly

H2.28 and H2.29 missed. H2.27's adjacent CDF load reached 0.993403× paired bsc and won five comparisons against H2.24, with a 0.255% aggregate gain. The accepted reference remains H2.24. Test an extension of H2.27 and include a separate portable H2.24 `-O2 -mtune=generic` lane against H2.24 `-O2 -mtune=znver3` and bsc 0e0.

The SIMD comparison sets a contiguous prefix of matched CDF lanes. Every matching lane contributes two set bits to movemask. For the H2.27 representation with implicit final boundary and explicit zero, replace trailing-zero counting on the inverted mask with population count on the mask itself. Divide by two and subtract the zero-endpoint contribution as before. The existing x86-64-v3 target supplies POPCNT. Keep all CDF updates, rank decisions, rANS state, bounds, and 12,056,427 locked archive bytes. Check every possible prefix and verify all seven archives byte-for-byte, including reconstruction and damage rejection.

Forecast before code. The expected D change is +0.3–2.2% over H2.24, central +1.0%, with 45% probability for this interval and 45% for parity in the first accepted pair. The exact model is unchanged, and the gain relies on shortened instruction dependencies and layout. Archive identity probability is 99%. For H2.24 generic on AMD, expected D change is −2% to +1% versus the tuned reference, 60% probability for that interval and 20% for parity with bsc.

Use the established ace-core CPU0 protocol under OVH-BENCH with A/A <2%, warmup ≥250 ms, ≥1 s per observation and five alternating rounds. Claim parity only after two independent accepted series on the same binaries both give exact D ≥ bsc. No Silesia.
