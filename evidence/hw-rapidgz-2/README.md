# HW-RAPIDGZ-2 — reproduce the BGZF comparison

Use the existing chr1 fixture from [HW-RAPIDGZ-1](../hw-rapidgz-1/README.md). Keep the exact FASTA, 16 KiB BGZF, original GZI and native HTSlib `region-time` binary; `prepare.py` checks their SHA-256 values against [passport.json](passport.json). The historical wrapper sources are [region.cpp](../../benchmarks/compressed-access/region.cpp) and [build-region.sh](../../benchmarks/compressed-access/build-region.sh). Python 3.12.12 with rapidgzip 0.16.2 plus Linux `taskset` and the shared OVH bench-lock wrapper are required for an on-host replay.

```sh
# From evidence/hw-rapidgz-2; set the six paths to the retained fixture and new work locations.
# RAM must be a nonexistent child of /dev/shm; WORK must be a new directory.
mkdir -p "$WORK"
bash "$BENCH_LOCK" --timeout 900 --who HW-RAPIDGZ-2-prepare -- \
  taskset -c 2 "$PYTHON" prepare.py "$CHR1_FASTA" "$BGZF" "$GZI" "$REGION_TIME" offsets.txt "$WORK" "$RAM"
"$PYTHON" bench.py "$WORK" run
"$PYTHON" reduce.py "$WORK" "$WORK"
```

The runner uses `~/yasha-context/tools/bench-lock` to acquire the shared lock for each timed pair; the preparation command holds the same lock only for correctness work. It checks full fixture identities before timing and uses the derived GZI for the four exact-member comparisons, and the separately generated native 16 KiB INDEXED_GZIP sidecar for the native diagnostic. The original, derived and native sidecars are included here. The native timed index uses 4,755 checkpoints; the derived GZI uses 15,500 including EOF. The archived results can be independently recalculated **without new timings**:

```sh
python reduce.py . /path/to/empty/output-dir
```

The original private fixture manifest contains host paths; all its file digests and its own SHA-256 are in the public passport. The five raw JSONL records contain the full 100,000 timed request samples; download the raw file if the web viewer truncates long lines. The table and gate audit select each pair before rounding.
