# Zstandard page decode, native versus pure Rust

## Result (2026-12-20)

The public [NYC TLC January 2024 Yellow Taxi Parquet](https://d37ci6vzurychx.cloudfront.net/trip-data/yellow_tripdata_2024-01.parquet) (49,961,641 B; SHA-256 `c4d59da7bbc8abaeeeb1727947ee93d9891a71acb42854bd80db1571b2030510`) was rewritten by Arrow Rust `parquet` 60.2.0 at Zstd levels 1, 3 and 9. Both decoders received the identical compressed payloads from each file. One pinned AMD EPYC 4344P logical CPU, compressed file in RAM, five paired ABBA rounds, decimal MB/s of decoded Parquet page payload.

| Zstd level | Full file (B) | Compressed page payload (B) | Native zstd MB/s | ruzstd MB/s | Native / ruzstd | A/A native / ruzstd |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 50,552,503 | 50,332,216 | 1,574.17 | 309.74 | 5.0823× | 0.2621% / 1.9696% |
| 3 | 46,784,937 | 46,564,657 | 1,331.34 | 278.25 | 4.7846× | 0.5760% / 1.6967% |
| 9 | 46,553,112 | 46,332,843 | 1,310.69 | 276.91 | 4.7334× | 0.3775% / 0.8513% |

All three generated files retain 2,964,624 source records and have 3,021 pages (437 dictionary pages and 2,584 V1 data pages) containing 75,096,365 decoded page-payload bytes. **9,063/9,063 pages were byte-exact** between both decoders and the native Parquet page reader, checked before and after timing. All six A/A gates passed (maximum 1.9696%, limit 3%). The maximum single-round A/B difference was 2.2365%. Nine preadmission waits produced no timed observations; no timed observations were rejected for load. The three rewritten file SHA-256 identities match before and after timing.

## Predictions

| Preregistered prediction | Measured fact | Outcome |
|---|---|---|
| Coordinator: native 1.5–3× faster, 60% | 4.7334–5.0823× | MISS |
| ChatGPT/HW: native 1.8–3.8× faster, 65% | 4.7334–5.0823× | MISS |
| Coordinator and ChatGPT/HW: native/ruzstd ratio lower at level 1 than level 9, 55% each | 5.0823× versus 4.7334× | MISS |

## Scope and reproducibility

Current `parquet` 60.2.0 has a `zstd` feature and no `ruzstd` backend switch. The native lane uses the same reusable `zstd::bulk::Decompressor` operation as the current Parquet codec, with zstd crate 0.14.5 and libzstd 1.6.0 via zstd-sys 2.2.0. The pure Rust lane uses `ruzstd::decoding::FrameDecoder::decode_all` with a reused context, crate 0.9.1. Compressed page extraction and native page-reader verification occur outside the timer; both lanes write to the same-sized reused output buffer. This comparison therefore measures decoded Parquet page payload throughput, without file read, Parquet decoding of values into Arrow arrays, or Wasm. A comparative full-reader timing requires a backend switch and was omitted; full native Arrow record reads are used for the correctness check.

- [Method and reproduction commands](README.md), [preregistration](CALIBRATION.md), [passport](passport.json), [Cargo.lock](Cargo.lock)
- Raw numeric timing observations [level 1](L1.tsv), [level 3](L3.tsv), [level 9](L9.tsv), [independently regenerated summary](summary.jsonl)
- [Admission boundary receipts](admission.jsonl), [source manifest](source-manifest.sha256)

The passport records versions, compiler/flags, CPU pinning, input and rewritten file SHA-256 identities, defined denominator and private receipt manifest hash. The full unsanitized host/process receipts are retained privately.
