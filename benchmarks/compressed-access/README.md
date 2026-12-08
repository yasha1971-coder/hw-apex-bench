# Compressed Access Benchmark

The workflow runs daily at 03:23 UTC once present on the default branch. Its run summary contains the tables. Download `compressed-access-report` from a successful run and open `index.html` for sorting. The report includes the runner receipts with individual batches, archive sizes and A/A results.

```sh
bash benchmarks/compressed-access/build.sh /tmp/cab
python3 benchmarks/compressed-access/run.py /tmp/cab --runner ubuntu-24.04 --output /tmp/receipt.json
```

Use Python 3.12, a current CMake, a C/C++ toolchain, make, zlib development files and network access to the pinned sources. Use a fresh work directory for each run. Pass `--check-only` for the short correctness check without timing. The workflow runs that check before its timed pilot. An A/A or exactness failure prevents the three-runner table from being published.

- Region reads use 256 shared 4 KiB offsets, including the first, a block boundary and the last possible read. ACEAPEX fast 3 uses 64 KiB blocks and zstd-seekable uses level 3 and 64 KiB frames. BGZF uses level 3 and includes its index in stored bytes. ACEAPEX and zstd-seekable use resident archive buffers. BGZF uses a persistent descriptor and a warm file cache.
- Parallel decompression uses one archive per codec and reports decimal MB/s including command startup, input and output. The 1, 2 and 4 columns show requested worker budgets. Codec support threads can differ. XZ uses 256 KiB indexed blocks, BGZF uses its native blocks, rapidgzip uses ordinary gzip input, pzstd uses its own multi-frame mode, Kanzi uses 256 KiB blocks, bsc uses 1 MiB blocks, and ACEAPEX fast 3 uses its default blocks.
- Search runs panvram `psearch parse` on the two upstream synthetic refrel3 fixtures. The operation is exact 23-mer matching on both strands, with contig boundaries preserved. The elapsed time includes loading and scanning the reference. The two baselines search the same uppercased one-contig-per-line records. Hit digests from `parse` and the full-decode `v1` oracle are checked against an independent coordinate calculation. `ripgrep` and `zstdgrep` must return the same coordinates. The report records the platform grep backend used by the pinned `zstdgrep` wrapper.

The acceptance thresholds and forecasts are in [CALIBRATION.md](CALIBRATION.md).
