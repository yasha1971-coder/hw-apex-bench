# Reproduce HW-ADAPT-MEAS-1

Use the hg38 chr1 FASTA and prepared REGION-CHECK reader and archives identified in the [manifest](raw/manifest.json). The shared offsets are the unchanged [HW-RAPIDGZ-1 trace](../hw-rapidgz-1/offsets.txt). Run from a Linux x86-64 checkout with CPython 3.12. Use the wheel locks for [indexed_gzip](../../codecs/python/indexed_gzip-requirements.txt), [Blosc2](../../codecs/requirements/blosc2-cp312-linux-x86_64.txt) and [rapidgzip](../../benchmarks/compressed-access/rapidgzip.txt).

~~~bash
bash evidence/hw-adapt-meas-1/run.sh "$PYTHON" "$BENCH_LOCK" 2 "$CHR1_FA" "$REGION_WORK" "$EMPTY_WORKDIR"
python evidence/hw-adapt-meas-1/report.py evidence/hw-adapt-meas-1/raw
~~~

The first command prepares archives and checks full restoration before collecting timings under OVH-BENCH. The second recomputes both fronts from the saved results. Read [RESULTS.md](RESULTS.md) for the measured scope and forecast outcomes.
