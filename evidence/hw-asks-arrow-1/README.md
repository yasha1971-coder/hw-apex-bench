# Parquet Zstandard page decode comparison

Apache Arrow Rust `parquet` 60.2.0 uses a native Zstandard codec with a reused bulk decompression context. This harness compares that codec operation with a reused pure Rust `ruzstd` 0.9.1 frame decoder on actual Parquet dictionary and data-page V1 payloads. Both read the same in-RAM compressed bytes, using the same sized output buffer. Full Arrow reads verify all records before timed runs, and the native Parquet page reader supplies the reference decoded page bytes. The harness does not measure Parquet query throughput or Wasm performance.

## Reproduce

On Linux x86_64 with Rust 1.100.1, a C compiler and Python 3, run:

```bash
curl -fL https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-01.parquet -o source.parquet
printf '%s\n' 'c4d59da7bbc8abaeeeb1727947ee93d9891a71acb42854bd80db1571b2030510  source.parquet' | sha256sum -c -
RUSTFLAGS='-C target-cpu=generic' cargo build --locked --release
target/release/arrow-zstd-pages prepare source.parquet data
sha256sum data/*.parquet
for level in 1 3 9; do
    taskset -c 2 target/release/arrow-zstd-pages bench data/zstd-$level.parquet "$level" 5 > "L$level.tsv"
done
python3 analyze.py L1.tsv L3.tsv L9.tsv
```

Select an available logical CPU in `taskset` and keep the system idle. The writer fixes 131,072 rows per row group, a 256 KiB data and dictionary page-size target, 20,000 rows per data page, and 1,024 writer batch rows. Every case includes both dictionary and data pages. Each decoder has independent A/B contexts, five rounds, 250 ms minimum warmup per observation and a one-second minimum timed sweep. The reported throughput is the median of five paired lane means, with A/A computed from the two lane medians. `analyze.py` validates receipt denominators, sample counts, warmup and verification records before summarizing. Source archive, generated archive and build identities are preserved in the result receipts.
