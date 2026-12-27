# HW-BLIZZ-2 — reproduce the low-level block-size follow-up

Use the unchanged C-Blosc2 v3.10.0 build and input fixture from [BLOSC-814-4](https://github.com/yasha1971-coder/hw-apex-bench/tree/5a2e328231e91c3f62b1afb2b2ec0d819f621031/evidence/blosc-814-4), exact shared library SHA-256 `e9604fb2c7edfec8b77fa5b15729d1a9ff16d4204f76b72143509f2f7e85e7de`. The new harness only adds explicit Blizz 256 KiB mode and preserves ordered physical block tag bytes. The five 16-bit input identities are fixed in `inputs.json`; no data regeneration is needed. The question is [Alted's 19 December comment](https://github.com/Blosc/c-blosc2/issues/814#issuecomment-7871188375).

```sh
# Copy this directory's scripts/inputs.json into a new WORK directory.
# PRIOR is the retained BLOSC-814-4 source/build/input directory.
bash "$BENCH_LOCK" --timeout 7200 --who HW-BLIZZ-2-prepare -- \
    bash "$WORK/prepare.sh" "$WORK" "$PRIOR" "$PYTHON"
# Register the exact newly compiled bench SHA and retained library SHA in passport.json first.
"$PYTHON" "$WORK/run.py" "$WORK" aa --group 1
"$PYTHON" "$WORK/run.py" "$WORK" negative
"$PYTHON" "$WORK/run.py" "$WORK" grid
"$PYTHON" "$WORK/reduce.py" "$WORK" "$WORK/summary"
"$PYTHON" "$WORK/classify_blizz.py" "$WORK/raw.jsonl" --phase grid > "$WORK/summary/block-inventory.csv"
```

If A/A group 1 fails, a single fresh independent group 2 is permitted before starting grid (same method and identities); keep both receipts. LOADED timing attempts are retained and only the same cell is retaken, up to three. Every measured cell uses the shared lock. The reducer withholds the full grid unless A/A and negative control pass, chronological admission is valid, and all 35 rows are CLEAN and byte-exact. The separate physical-block inventory parses stored Blizz tag semantics at the pinned codec revision. Sentinels 128/129/130/131 mean memcpy/chunk-special/run-special/raw; ordinary tags are actual on-disk tag bytes. Majority denominator is all actual blocks in the chunk, including special/other.

To replay existing evidence without running benchmark code, run `python reduce.py . /path/to/empty/output-dir` and `python classify_blizz.py raw.jsonl --phase grid` from this evidence directory. See CALIBRATION and passport for the full execution boundary and fixed comparisons.
