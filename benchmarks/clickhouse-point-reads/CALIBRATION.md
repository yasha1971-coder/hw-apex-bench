# HW-CLICKHOUSE-1 — point reads on ClickBench

The experiment varies MergeTree compression block settings and primary-key granularity. [Milovidov's reply](https://github.com/ClickHouse/ClickHouse/issues/133633#issuecomment-7718367548)

Use the official ClickBench `hits_0.parquet`, a one-million-row shard of the 100-million-row dataset. Pin ClickHouse Stable 26.11.21.36 at `cdf307afdd103888017b98e9a287c81f5a48f838`. Record the release binary SHA-256, the input SHA-256, every effective setting and command, and the ace-core CPU, affinity, storage and cache controls. [ClickBench](https://github.com/ClickHouse/ClickBench)

## Design and hypotheses

- Compare LZ4, ZSTD(1), and ZSTD(3) with min/max block pairs of 4/16, 16/64, 64/1024, and 256/1024 KiB. For each pair test granularity 8192 and, respectively, 512, 2048, 2048, or 32768. At eight uncompressed bytes per row, the first, second, and last alternatives match the minimum block target. The 64 KiB minimum already matches 8192, so the 2048 alternative tests smaller marks with the same block policy. Disable adaptive byte granularity. String and narrow integer streams have different physical mark sizes.
- Use a unique UInt64 primary key, one nonpartitioned Wide part after two inserts and an explicit `OPTIMIZE TABLE FINAL`, and equality against one actual primary key. Use separate projections of UInt64, DateTime, String, and Int16 on the same table. Assert one row per query and exact equality with the source row. Record `SelectedParts`, `SelectedMarks`, the mark layout and stored bytes.
- Take two passes over the same 1000 randomly sampled unique keys for each projection and cache policy. The warm arm preloads file pages and warms the server. In the cold arm, evict only the isolated test part's data and mark file pages and drop the isolated server mark cache before each probe. Verify data-page residency with `mincore`. The primary-key index stays resident. Separate any unverified cold measurements.
- Record integer `query_duration_ms`, the server wall interval from the query log's start and finish microsecond timestamps, and monotonic HTTP round-trip microseconds. Exclude preparation, log flush, cache operations, and offline verification from the timers. Use the same HTTP, CPU affinity, codecs, and settings in both passes. A/A fails at a relative p50 or p99 difference above 5%, evaluated separately. A zero/zero integer duration is below timer resolution. Keep failed observations, without ranking them.

HW predictions recorded before timing:

1. ZSTD(1) UInt64 with 16/64 KiB and granularity 2048 reads at least 2× fewer decompressed bytes per point than 64/1024 KiB and granularity 8192, 75%. The UInt64 projection is the WatchID column, which is also the primary key.
2. The same 16/64 KiB change at fixed granularity 8192 improves median decompressed bytes by less than 20%, 75%. An eight-byte column already presents a 64 KiB granule.
3. Warm server p50 improves by at least 10% at 16/64 KiB with granularity 2048 and stays within the 5% A/A gate in both compared cells, 55%.
4. ZSTD(1) stored UInt64 bytes increase by no more than 8% for 16/64 KiB and 2048 relative to 64/1024 KiB and 8192, 70%.
