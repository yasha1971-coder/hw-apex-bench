# Compressed Access Benchmark

The workflow runs daily at 03:23 UTC once present on the default branch. Its run summary contains the tables. Download `compressed-access-report` from a successful run and open `index.html` for sorting. The report includes the runner receipts with individual batches, archive sizes and A/A results.

```sh
bash benchmarks/compressed-access/build.sh /tmp/cab
/tmp/cab/venv/bin/python benchmarks/compressed-access/run.py /tmp/cab --runner ubuntu-24.04 --output /tmp/receipt.json
```

Use Python 3.12, a current CMake, a C/C++ toolchain, make, zlib development files and network access to the pinned sources. Use a fresh work directory for each run. Pass `--check-only` for the short correctness check without timing. The workflow runs that check before its timed pilot. An A/A or exactness failure prevents the three-runner table from being published.

- Region reads use 256 shared 4 KiB offsets, including the first, a block boundary and the last possible read. ACEAPEX fast 3 uses 64 KiB blocks and zstd-seekable uses level 3 and 64 KiB frames. BGZF uses level 3. ACEAPEX and zstd-seekable use resident archive buffers. BGZF and rapidgzip use persistent handles and warm file caches. The rapidgzip timings include Python seek and read calls. Stored bytes include each required sidecar.
- Parallel decompression uses one archive per codec and reports decimal MB/s including command startup, input and output. Each runner has tables for 1, 2 and 4 requested workers with absolute D followed by the gain over one. A separate build wraps the stock ACEAPEX worker launch and records CPU time around each actual worker function and the caller, using the thread clock on Linux and Mach accounting on macOS. Throughput uses the uninstrumented build. The warmed 128 MiB RAM-copy probe reports one-way useful MB/s as an empirical ceiling.
- Search uses all of UCSC hg38 chr22 as the target and hg19 chr22 as the refrel3 reference. Four rows use panvram `psearch parse`, `zstdcat | rg`, `xzcat | rg` and `rg` on raw text. The two pipelines use different compressed representations of the same uppercase chromosome and perform fresh decompression for each query. The same exact 23-mer keys and strand rules apply to every row. Panvram setup includes opening the reference and archive metadata, while its query time includes the pattern-dependent reference scan. The baselines use no persistent load or index. Each of five sessions issues 100 separate queries. The table reports the cumulative time at queries 1, 10 and 100 plus setup separately. All coordinates are verified against overlapping byte search. Each archive is also restored and checked byte for byte. Panvram stored bytes include its reference.

See the [original calibration](CALIBRATION.md) and the [revision calibration](REVISION_CALIBRATION.md).
