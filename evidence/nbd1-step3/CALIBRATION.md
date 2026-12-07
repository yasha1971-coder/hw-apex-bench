# NBD-1 step 3 — forecast, 2026-12-07

Use the identical 1,126,711,296 B NYC taxi SQLite image and six Step 2 exports on ace-core CPU0. The SQL result tells Yakov how much the block-read advantage survives at application level. SQLite's INTEGER PRIMARY KEY B-tree is keyed by rowid on this image. The measured query is the same SQL in all six cases.

- P1 (75%): for both fast 7 and 8, point-query p50 is 1.05–1.50× raw and zstd-seekable 3/19 are 1.15–1.90× slower than fast. Step 2 cold 4 KiB p50 was 19.88 µs raw, 27.97/28.18 fast and 58.76/59.41 zstd. The SQL and FUSE work adds a common cost.
- P2 (65%): for each fast level, the geometric differences seen on individual point reads shrink on range and analytical work. Specifically, the advantage over zstd 3 in each query class, measured as zstd/fast p50, will be smaller than the point-query advantage. Sequential and CPU-heavy work should amortize individual reads.
- P3 (65%): fast 7/8 throughput exceeds both zstd levels at queue depths 4 and 16. The gain from queue 4 to 16 is 0–25% for each fast level with a single server worker.

Five rounds with precomputed seeded rowids (seed 20261207300 plus round). Per round: 1,000 distinct uniformly sampled rowids (SELECT total_amount WHERE rowid = ?), 100 seeded contiguous windows of 4,096 rowids (SELECT count(*), round(sum(total_amount),2) WHERE rowid BETWEEN ? AND ?), and one complete grouped aggregation (SELECT PULocationID, count(*), round(sum(total_amount),2) FROM trips GROUP BY PULocationID ORDER BY PULocationID). Measure prepare/execute and materialize the result at the SQLite client after opening the connection. For each query class use a fresh read-only SQLite connection and fresh nbdfuse mount, a 2 MiB SQLite cache, mmap disabled and in-memory temp storage. Keep normal nbdfuse/kernel read-ahead. Ensure every result equals a direct raw SQLite reference generated outside timings. Report pooled empirical p50/p99, medians of five batch totals and cumulative measured query time. Analytical p99 is the slowest of five and is descriptive.

Separate queue test uses 5,000 4 KiB reads per round, the five concatenated Step 2 traces rotated by round, a single asynchronous libnbd connection and the same one-worker nbdkit settings. Keep up to four or sixteen requests outstanding, replenish on each poll, verify every returned block against the raw bytes after timing. Report median decimal MB/s and depth-16/depth-4. Keep image/archives in OS cache and pin client, nbdkit and nbdfuse to CPU0. Warm the core at least 250 ms before timed work. Alternate export order and reverse the depth order across rounds.

Run boundary reads, full export SHA-256 and PRAGMA integrity_check through NBD on all six variants. A/A is paired fast 7 with the same per-round inputs in both lanes. Stop the grid if A/A fails the Step 2 limits: p50 and batch totals/throughput ≤5%, p99 ≤10%. Apply the same OVH-BENCH lock and Step 2 short/long load admission and retain rejected records. For the final relative line use the SQL p50 ratios for both fast levels against raw and each zstd level, by query class.

## Scheduling note, 2026-12-07

The first xz group took about 31.5 s and crossed the load ceiling in three attempts
that started at load1 0.76–0.95. Start subsequent xz groups only after load1
has fallen to 0.20 or below, to leave time for the measurement's own processes.
The Step 2 acceptance calculation, A/A, existing CLEAN receipts, inputs, and
predictions continue to apply. Keep all earlier attempts.

The low-start wait repeatedly found no window for the combined xz group. For
further xz rounds, admit each of the three SQL workloads and two queue depths
separately. The 21 s aggregation starts at load1 ≤0.45 for headroom. The other
four xz tests use the ordinary short-run admission. Each sub-run uses the same
query or queue arguments, fresh server, warm-up, timers and byte comparison as
before. Hold the lock only for one sub-run. Combine five CLEAN sub-runs of the
same round in the summary and retain any already-CLEAN whole round instead.

Two individually admitted xz aggregations still crossed load1 1.0 at the end.
Schedule the aggregation at load1 ≤0.30. On WAIT or LOADED, continue the rest
of the round and retry pending aggregations in round order after the grid.
This only alters scheduling. Every included observation still passes the
same boundary checks and keeps its original round and workload.
