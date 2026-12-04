# H2.31 — independent hardware CRC32C chains

H2.24 decodes 41,943,040 DEV-2 bytes and checks 12,056,427 compressed bytes plus the restored bytes. Each existing CRC32C advances one serial SSE4.2 chain eight bytes at a time. At the observed rate, the sum of those two scans has room for a few milliseconds per DEV-2 replay. H2.28 and H2.29 missed the exact parity target on changes in entropy decoding. This experiment starts independently from H2.24 and changes only the complete archive checksum implementation.

Use three independent hardware CRC32C chains on consecutive 2 KiB segments. Advance the first two states by the exact number of zero bytes and combine the linear CRC state with XOR. Use the existing serial chain for the header, short buffers and tails. Keep the two archive CRC checks, their original bounds and their existing order. The reflected Castagnoli polynomial, initial state and final complement remain identical. No change to encoding decisions, archive bytes, ISA or decode API. Require the standard `123456789` check, exact comparison with serial CRC across alignments and boundary lengths, and all locked archive re-encode, reconstruction and damage controls.

Forecast before code. The expected D change is +0.3–1.6% over H2.24, central +0.85%, with 55% probability for this interval and 40% for parity in the first accepted pair. The two scans can be limited by memory and the checksum gain may be smaller than the instruction-chain estimate. Archive identity probability is 99%.

Use ace-core CPU0 under OVH-BENCH with A/A <2%, warmup ≥250 ms, ≥1 s per observation and five alternating rounds against H2.24 and bsc 0e0. Require exact D ≥ bsc in two independent accepted series with identical binaries. No Silesia.
