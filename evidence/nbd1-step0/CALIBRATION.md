# NBD-1 step 0 — preregistration, 2026-12-06

Determine whether cold random 4 KiB reads through an xz-compressed NBD export leave room for a 10× reduction on ace-core. Use the same SQLite image with nbdkit file, file plus the xz filter on 1 MiB blocks, and file plus the xz filter on 64 KiB blocks. Use stock implementations, one core (CPU0) and one connected client per timing. The software pins are Ubuntu nbdkit 1.24.1-2ubuntu4, libnbd 1.10.5-1, xz 5.2.5-2ubuntu1.2 and SQLite 3.37.2-2ubuntu0.10. Prepare the two archives with xz -6, CRC64 and the stated block sizes.

The image contains 9,554,778 January–March 2024 yellow taxi trip records from the NYC Taxi and Limousine Commission, imported with DuckDB 1.4.4 and its pinned SQLite extension. The uncompressed image is 1,126,711,296 B (275,076 pages of 4,096 B). Its SHA-256 is `1cab652605d1b9538c54b1a2bac05965d7cbc18570ad2c7034adbbc1c7aa8e7c`. The three source hashes and image hashes accompany the result. [NYC TLC Trip Record Data](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page)

**HWAB-NBD reuse.** Reuse the stock nbdkit file/xz transport, libnbd client, cold data-block trace generator, per-request raw byte check and p50/p99 reduction from HWAB-NBD-1c. HWAB-NBD-1c measured Fedora 45 at xz 1–64 MiB with 27.08/34.41 ms cold p50/p99 at 1 MiB and 0.0138/0.0219 ms on raw. HWAB-NBD-2b measured Fedora 45 qcow2 with zstd or zlib and the same raw control. This campaign uses only the new SQLite image. [HWAB-NBD-1c](../hwab-nbd-1-20261121/README.md) · [HWAB-NBD-2b](../hwab-nbd-2-20261122/README.md)

## Forecasts recorded before timing

- P1 (85%) predicts that 64 KiB xz leaves at least 10× headroom over raw NBD at both cold p50 and p99. Expect cold p50 of 0.45–2.5 ms at 64 KiB, 8–30 ms at 1 MiB and 0.010–0.050 ms on raw. The old 1 MiB result corresponds to about 37 MiB/s of cold block decoding. Blocks at 64 KiB can reduce per-read byte work by a factor of 16, with remaining filter and transport overhead.
- P2 (80%) predicts that the cold p50 at 64 KiB is at least 5× lower than at 1 MiB.

Close the 10× question if the fastest xz p50 is at most 0.10 ms, or if its p50 or p99 is below 10× its raw counterpart. Report the ratios and the absolute latencies either way. The raw comparison is a reference for this NBD path.

## Method and admission

Verify `PRAGMA integrity_check` and the complete uncompressed SHA-256 from the SQLite file mounted read-only over a live NBD export via stock nbdfuse, on all three exports. For timing, use warmed files in the OS page cache and fresh nbdkit servers on Unix sockets with stock xz cache depth 8. Use 1,000 aligned cold offsets per round from the previous 1 MiB trace generator. Each station uses the same offsets in that round. Excluding the last eight 1 MiB data blocks keeps the same trace cold at both block sizes. Hash both the NBD and raw response for every read.

Sequential throughput is one full logical read through a fresh export with stock nbdcopy, one reader, 1 MiB requests, no extent skipping and a null sink. The wall interval includes the client connection and shutdown. One observation includes the cold trace and sequential traversal. Rotate the three exports in five rounds. Use the median of per-round p50/p99 and sequential throughput, with the old interpolation for quantiles.

A/A is two identical xz 64 KiB lanes on matched traces over five rounds. Require median spreads at most 5% for p50 and sequential throughput and at most 10% for p99, with zero byte-compare failures. Preserve failed attempts and withhold the grid on an A/A failure. Run timing under `flock /run/lock/ovh-bench.lock`. CROWN-1 admission applies as approved for CROWN-3. Up to five minutes require load1 ≤1.0 at both boundaries. Over five minutes require start load1 <0.3 and no foreign process above 10% CPU in the two boundary top samples. Log UTC, loadavg, nproc and the sampled foreign processes. Exclude LOADED attempts and retain them. No publication.
