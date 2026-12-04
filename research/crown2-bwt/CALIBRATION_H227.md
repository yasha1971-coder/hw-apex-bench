# H2.27 — adjacent CDF load on the accepted tuned build

The accepted H2.24 build ran at 86.604 MB/s against bsc at 87.119 in the clean H2.26 pair. It needed +0.594% to meet parity in that series. H2.19's independent adjacent-endpoint CDF implementation gave +0.372% on H2.17 with five of five paired rounds faster. That was below its advancement gate. This is a new combination with the accepted H2.21 binary-suffix path and H2.24 -O2 -mtune=znver3 build, not a repeat of H2.19.

Apply only the exact H2.19 CDF model representation and adjacent interval load to H2.24. Keep the same binary transition arithmetic, inverse wrapper, flags, compiler, ISA, all other translation units, and 12,056,427 B of locked archives. Use the existing scalar model equivalence test and archive restoration and damage checks.

Forecast before code. The expected D change is +0.2–1.5% vs H2.24, centered at +0.7%, with 45% probability for this interval and 35% for parity with same-run bsc. Exact archive identity probability is 99%. The original measured effect is small and can change with the accepted code layout.

Use the same ace-core CPU0 protocol under OVH-BENCH with A/A <2%, warmup ≥250 ms, measurement ≥1 s per observation, and five alternating rounds against H2.24 and bsc. A candidate may advance with at least 1% improvement and four faster pairs, or with parity confirmed in two independent paired series on identical binaries. No Silesia.
