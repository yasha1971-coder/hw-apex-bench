# H2.32 — combine the CDF and checksum candidates

H2.30 reached 87.470 MB/s against bsc at 87.559 MB/s in the same DEV-2 series. It gained 0.745% against H2.24, and exact parity in that pair would need another 0.102%. H2.31 passed 8,736 direct serial CRC32C comparisons and a known check vector. Its full decode effect has yet to be measured.

Keep the two changes separate in compilation and test them in one four-lane paired series. Lanes are accepted H2.24, H2.31 (checksum only), H2.32 (the H2.30 entropy object with the H2.31 archive checksum object), and bsc 0e0. Every other linked object and each corpus byte stay identical. Both candidate paths are subject to the same archive re-encode, reconstruction and damage controls. Expected total remains 12,056,427 B.

Forecast before combining objects. Expected H2.32 gain is +0.8–2.2% over H2.24, central +1.4%, with 55% probability for this interval and 70% for exact parity in the first accepted series. The CRC loops and CDF changes operate in separate phases, but changes in latency or memory behavior can limit the combined gain. Archive identity probability is 99%.

Use the established ace-core CPU0 protocol under OVH-BENCH with A/A <2%, warmup ≥250 ms, ≥1 s per observation and five alternating rounds. Claim parity only after two independent accepted series on the same binaries both give exact D ≥ bsc. No Silesia.
