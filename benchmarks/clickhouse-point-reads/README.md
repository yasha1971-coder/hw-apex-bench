# MergeTree compression blocks for point reads

This benchmark measures equality lookups on a single MergeTree part while varying the compression block limits and primary-key granularity. It uses the official first one-million-row ClickBench Parquet shard on an EPYC 4344P and ClickHouse Stable 26.11.21.36. [ClickBench](https://github.com/ClickHouse/ClickBench) · [ClickHouse discussion](https://github.com/ClickHouse/ClickHouse/issues/133633#issuecomment-7718367548)

- Run the same 1,000 distinct WatchID equality lookups for each UInt64, DateTime, String, and Int16 projection. Compare each result with the exact source value. Confirm use of the primary-key index and record selected marks and parts.
- Compare granularity 8192 with a second granularity at each block pair. Two inserts precede `OPTIMIZE TABLE FINAL`. Verify one complete Wide part and check its stored integrity before reading.
- Warm results use resident data files. Cold results use verified eviction of the specifically selected part files and an empty mark cache, with the primary-key index still resident. The isolated server uses buffered ext4 reads. Loopback and query execution are within the client timer. Cache preparation and log extraction are outside both timers.

[Predictions and admission rules](CALIBRATION.md) · [Comparisons and predictions](KEY-RESULTS.md) · [Results and A/A](RESULTS.md) · [Raw receipts and checksums](evidence/) · [Query log fields](https://clickhouse.com/docs/reference/system-tables/query_log)

The server p50 and p99 are reported from its microsecond start and finish timestamps, with the integer millisecond `query_duration_ms` alongside. The client timer adds loopback transport. `CompressedReadBufferBytes` is after decompression, and `ReadCompressedBytes` is before decompression. These are query-wide counters. A projection can require reading key data as well as payload data. [Pinned ProfileEvents definitions](https://github.com/ClickHouse/ClickHouse/blob/cdf307afdd103888017b98e9a287c81f5a48f838/src/Common/ProfileEvents.cpp)

For ZSTD(1) WatchID, changing the block range from 64/1024 KiB to 16/64 KiB at 8192 rows per mark left median decoded bytes unchanged. With 2048 rows per mark, median decoded bytes fell from 65,536 to 16,384 warm and from 67,504 to 24,208 cold. Warm server p50 fell by 5.32%. The two warm p99 series failed A/A. [Controlled comparisons](KEY-RESULTS.md) · [Run passport](passport.json)

## Repeat

Use Python 3.10+, Linux, two distinct allowed physical cores, and an ext4 scratch filesystem. Download the [pinned amd64 release](https://packages.clickhouse.com/tgz/stable/clickhouse-common-static-26.11.21.36-amd64.tgz) and [input shard](https://datasets.clickhouse.com/hits_compatible/athena_partitioned/hits_0.parquet). Check the official [release SHA-512](https://packages.clickhouse.com/tgz/stable/clickhouse-common-static-26.11.21.36-amd64.tgz.sha512) and extract the `usr/bin/clickhouse` executable. The runner verifies the binary and input SHA-256 before creating its isolated instance.

Run from this directory. The lock must belong to the machine's shared benchmarking queue.

```bash
OVH_BENCH_LOCK=/run/lock/ovh-bench.lock bash run.sh \
  --binary /path/to/clickhouse --dataset /path/to/hits_0.parquet \
  --server-cpu 2 --client-cpu 3 --output ./point-read-run \
  && python3 summarize.py ./point-read-run
```

The release binary is required because the check is tied to one published build and data file. Use `--smoke` with `summarize.py --min-requests 5` for one small verification cell.
