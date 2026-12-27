# Reproduce HW-LIBDEFLATE-483

Historical question: [libdeflate #483](https://github.com/ebiggers/libdeflate/issues/483). [Preregistration](CALIBRATION.md) fixes the historical size-only and current-release timing scopes. `sources.json` enumerates downloadable immutable source archive URLs and SHA-256; fetch those five files into an empty working directory and check every length and digest. Copy the evidence scripts into that directory. On Linux, GCC 11.4, CMake, Python 3.11+ and the libcrypto.so.3 runtime are required. No system zlib is linked into the harness.

```sh
# WORK is a new absolute directory; paths are to the exact retained, pinned source fixtures.
bash "$BENCH_LOCK" --timeout 7200 --who HW-LIBDEFLATE-483-build -- \
  timeout 7200 bash "$WORK/build.sh" "$WORK"
bash "$BENCH_LOCK" --timeout 7200 --who HW-LIBDEFLATE-483-prepare -- \
  taskset -c 2 "$PYTHON" "$WORK/prepare.py" "$WORK" "$SILESIA_TAR" "$ENWIK8" \
  "$T2T_GZIP" "$FASTQ_PARENT" "$ZSTD_SOURCE_TAR"
"$PYTHON" "$WORK/run.py" "$WORK" historical
"$PYTHON" "$WORK/run.py" "$WORK" control
"$PYTHON" "$WORK/run.py" "$WORK" run
"$PYTHON" "$WORK/reduce.py" "$WORK/inputs.json" "$WORK/historical.jsonl" "$WORK/raw.jsonl" "$WORK/summary"
```

The runner uses `~/yasha-context/tools/bench-lock` for every individual correctness check and timed cycle; it validates input length/SHA before and after each cycle and preserves every admission attempt. `run --file <id>` can resume a selected file; it skips admitted cycles and does not retry A/A failures. The historical binary only encodes, and validates with libdeflate (no historical zlib-turbo decoder). Its zlib-wrapped payload is checked against raw bytes. The current binary validates all three archives through both decoders and checks output guard bytes. Current C/D time covers native whole-stream codec calls with reset/finish, buffers and contexts preallocated, data in memory. The original published compression times include init/end and were best-of-two on a different CPU; their size anchors are the reproduction target.

Once receipts are saved, offline replay requires no benchmark hardware:

```sh
python reduce.py inputs.json historical.jsonl raw.jsonl /path/to/empty/output-dir
```

The raw JSONL retains admitted and excluded cycles. A/A rejection is explicit per codec/file/metric; aggregate group throughput is withheld if any required component is withheld. Raw archive sizes are unrounded; percentages and speed ratios are derived afterward. All user-facing measurements require the source/binary/input passport.
