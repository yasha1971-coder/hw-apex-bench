# Compressed Access Benchmark

The workflow is scheduled for 03:23 UTC on the default branch. Search is enabled by default. Download `compressed-access-report` from a successful run and open `index.html` for sorting. The report includes the runner receipts with individual batches, archive sizes and A/A results.

```sh
bash benchmarks/compressed-access/build.sh /tmp/cab
/tmp/cab/venv/bin/python benchmarks/compressed-access/run.py /tmp/cab --runner ubuntu-24.04 --output /tmp/receipt.json
```

Use Python 3.12, a current CMake, a C/C++ toolchain, make, zlib development files and network access to the pinned sources. Use a fresh work directory for each run. Pass `--check-only` for the short correctness check without timing. The workflow runs that check before its timed pilot. An A/A or exactness failure prevents the three-runner table from being published.

- Region uses 256 shared 4 KiB requests at g = 4, 16 and 64 KiB. Each row has one persistent reader and an in-memory archive. ACEAPEX uses fast 3 and zstd-seekable uses level 3. BGZF and rapidgzip share exact-sized level-3 BGZF members. If a full 64 KiB member cannot fit the format's 65,536-byte on-disk limit, the cell fails with its offset. Compressed and decoded bytes are counted separately from latency. Stored bytes include the index where needed. Enable daily region with `COMPRESSED_ACCESS_REGION=true` after validation on the three runners. See [REGION-CHECK](../../evidence/region-check/RESULTS.md).
- Search uses all of UCSC hg38 chr22 as the target and hg19 chr22 as the refrel3 reference. Four rows use panvram `psearch parse`, `zstdcat | rg`, `xzcat | rg` and `rg` on raw text. The two pipelines use different compressed representations of the same uppercase chromosome and perform fresh decompression for each query. The same exact 23-mer keys and strand rules apply to every row. Panvram setup includes opening the reference and archive metadata, while its query time includes the pattern-dependent reference scan. The baselines use no persistent load or index. Each of five sessions issues 100 separate queries. The table reports the cumulative time at queries 1, 10 and 100 plus setup separately. All coordinates are verified against overlapping byte search. Each archive is also restored and checked byte for byte. Panvram stored bytes include its reference.

The experimental parallel axis stays off with `COMPRESSED_ACCESS_PARALLEL=false`. Setting the flag to `true` enables its dependency build, measurements and report sections. Its accepted pilot is recorded in [the revision report](../../evidence/bench-auto-2/REVISION.md).

BENCH-AUTO-3 enables `COMPRESSED_ACCESS_FM=true` for SDSL-lite 2.1.1, a GPL-3.0-or-later FM-index built as a separate executable from pinned sources. Its Huffman-shaped wavelet tree uses RRR bitvectors and SA/ISA sampling rates of 32/64. Build time, loading the finished index, 1/10/100 queries and 4 KiB extract time are reported separately. The arbiter verifies all hit coordinates, all extract ranges and the complete chr22 restoration from the saved index alone. See the [FM-index calibration](FM_CALIBRATION.md).

See the [original calibration](CALIBRATION.md) and the [revision calibration](REVISION_CALIBRATION.md).
