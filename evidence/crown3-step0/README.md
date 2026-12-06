# CROWN-3 step 0

The local record compares the new fast-level numbering on the pinned ACEAPEX dev commit with the complete misa77 v0.9.0 ladder on ace-core. LZ4 levels are measured through the same LZ4 Frame API at each level. The LZ4 and zxc sources are pinned by the lzbench tree. The build compares all vendored misa77 translation units and headers to the v0.9.0 tag.

```sh
bench_work=$(mktemp -d)
bash build.sh "$bench_work"
mkdir -p "$bench_work/inputs"
ln -s /path/to/silesia.ref.tar "$bench_work/inputs/silesia"
ln -s /path/to/enwik8 "$bench_work/inputs/enwik8"
bench_sha=$(sha256sum "$bench_work/lzbench/lzbench" | cut -d ' ' -f1)
python3 run.py collect "$bench_work" "$bench_sha" silesia enwik8
python3 report.py "$bench_work/runs" "$bench_work/report"
```

Add the three original DEV-L components under `inputs/devl-python`, `inputs/devl-x86` and `inputs/devl-web`. Run the same collector with those labels. The collector checks lengths and SHA-256 against the known identities and records full SHA-256. It takes the OVH-BENCH lock for each timed observation and resumes from accepted receipts. It never uses an excluded attempt in the medians.

The CSV includes exact stored bytes and median times. The Pareto markers use both values before rounding. The second table compares the misa77 frontier to the sampled fast ladder at the preregistered density and decode tolerances. [CALIBRATION](CALIBRATION.md) · [RESULTS](RESULTS.md)
