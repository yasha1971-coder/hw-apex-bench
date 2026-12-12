# Indexed plain gzip on hg38 chr1

Use the verified [REGION-CHECK](../region-check/) fixture and its prepared `chr1-16384` archives and `bin/region-time`. The benchmark requires GNU gzip, Python 3.11 or later, rapidgzip 0.16.2, and Linux `taskset`.

```sh
bash evidence/hw-rapidgz-1/run.sh "$PYTHON" "$BENCH_LOCK" 2 "$CHR1_FASTA" "$REGION_WORK" "$WORK"
```

`BENCH_LOCK` is the common ace-core wrapper. `WORK` is a dedicated output directory. Run preparation and timing on the same pinned core. See the [preregistration](CALIBRATION.md) for timing boundaries, checks and the A/A rejection rule.
