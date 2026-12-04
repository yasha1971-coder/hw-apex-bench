# H2.20 — profile-guided build of categorical entropy

Start from H2.17 at 78.997 MB/s vs 87.763 for bsc. The original H2.15 profile puts 16.164 cycles/B in rANS state and 7.794 in CDF lookup and update, and the sample addresses span a large inlined categorical decoder. Test whether GCC's measured branch and call frequencies improve code layout, without changing its algorithm.

Use the same pinned source, compiler, ISA, run script, libsais, bsc, and archives. Compile only the entropy_qf.cpp translation unit with profile generation and use. Train it without timing on d2_text_en and d2_x86 from the locked DEV-2 archive roster, using full verification. Score all seven pieces in the usual paired run and separately score the five pieces omitted from training. Require valid nonempty profile data, fail missing or mismatched profiles at compilation, and check that the measured executable contains no instrumentation. No source or container format changes.

Forecast before code. The expected D change is +2–9% vs H2.17, centered at +5%, with 45% probability for this interval and 8% for parity with same-run bsc. Exact archive identity has probability 99%. Code layout and specialization can help the hot decoder, but alternative layout can also add spill or instruction-cache costs.

Use the same CPU0 OVH-BENCH method with A/A <2%, warmup ≥250 ms, ≥1 s per observation and five pairs. Promote the build only if all byte and damage controls pass, aggregate D improves at least 1%, at least four of five pairs are faster, and withheld-piece D also improves. Score parity using the exact same-run ratio. No Silesia.
