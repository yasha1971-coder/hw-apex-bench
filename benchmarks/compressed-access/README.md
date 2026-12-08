# Compressed Access Benchmark

The workflow runs daily at 03:23 UTC on the default branch. It publishes region reads and search in the run summary. Download `compressed-access-report` from a successful run and open `index.html` for sorting. The report includes the runner receipts with individual batches, archive sizes and A/A results.

```sh
bash benchmarks/compressed-access/build.sh /tmp/cab
/tmp/cab/venv/bin/python benchmarks/compressed-access/run.py /tmp/cab --runner ubuntu-24.04 --output /tmp/receipt.json
```

Use Python 3.12, a current CMake, a C/C++ toolchain, make, zlib development files and network access to the pinned sources. Use a fresh work directory for each run. Pass `--check-only` for the short correctness check without timing. The workflow runs that check before its timed pilot. An A/A or exactness failure prevents the three-runner table from being published.

- Region reads use 256 shared 4 KiB offsets, including the first, a block boundary and the last possible read. ACEAPEX fast 3 uses 64 KiB blocks and zstd-seekable uses level 3 and 64 KiB frames. BGZF uses level 3. ACEAPEX and zstd-seekable use resident archive buffers. BGZF and rapidgzip use persistent handles and warm file caches. The rapidgzip timings include Python seek and read calls. Stored bytes include each required sidecar.
- Search uses all of UCSC hg38 chr22 as the target and hg19 chr22 as the refrel3 reference. Four rows use panvram `psearch parse`, `zstdcat | rg`, `xzcat | rg` and `rg` on raw text. The two pipelines use different compressed representations of the same uppercase chromosome and perform fresh decompression for each query. The same exact 23-mer keys and strand rules apply to every row. Panvram setup includes opening the reference and archive metadata, while its query time includes the pattern-dependent reference scan. The baselines use no persistent load or index. Each of five sessions issues 100 separate queries. The table reports the cumulative time at queries 1, 10 and 100 plus setup separately. All coordinates are verified against overlapping byte search. Each archive is also restored and checked byte for byte. Panvram stored bytes include its reference.

The experimental parallel axis stays off with `COMPRESSED_ACCESS_PARALLEL=false`. Setting the flag to `true` enables its dependency build, measurements and report sections. Its accepted pilot is recorded in [the revision report](../../evidence/bench-auto-2/REVISION.md).

See the [original calibration](CALIBRATION.md) and the [revision calibration](REVISION_CALIBRATION.md).
