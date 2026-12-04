# H2.24 — compiler scheduling and code size for accepted H2.21

Start from H2.21. It ran at 85.503 MB/s against bsc at 87.751 in the H2.22 pair. The H2.15 profile assigns 23.54% of cycles to the rANS state path. The hot decoder contains a long inlined chain of dispatch, CDF updates, refill, and list updates. Profile feedback on the older entropy path earned 4.93%, while on H2.21 it earned 0.52%. Test two offline code-generation points, keeping the already accepted reader source.

Recompile only entropy_qf.cpp with the identical compiler and x86-64-v3 ISA. Variant A adds GCC's znver3 tuning. Variant B adds that tuning and makes -O2 the final optimization level for that TU. Both use the same H2.21 inverse wrapper, byte contract and remaining objects. No profile training. Build an unmodified exact-text control before changing flags. Run each independently against H2.21 and bsc in one four-lane paired series.

Forecast before code. A: +1–5% expected, central +2.5%, 45% probability for this interval and 35% for parity. B: −3–4% expected, central +1%, 50% probability for this interval and 20% for parity. Archive identity probability is 99% for each. Tuning may favor the actual AMD instruction mix. Lower optimization may reduce footprint or lose profitable inlining and scheduling.

Verify archive SHA-256, full restoration and damage rejection before timing. Use the same ace-core CPU0 protocol under OVH-BENCH with A/A <2%, warmup ≥250 ms, measurement ≥1 s per observation, and five alternating rounds against H2.21 and bsc. Promote a change if aggregate D improves at least 1% and at least four of five pairs are faster. Any exact parity pass needs a fresh confirmation on the same binaries. No Silesia.
