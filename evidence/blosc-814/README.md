# BLOSC-814 reproduction

Run on Linux x86-64 with GCC, CMake, Git, Python 3.10–3.12, NumPy 1.26.4, `taskset` and `flock`. The build script pins both libraries and the newer library’s bundled LZ4 and zstd versions. The commands below use the registered CPU0 pin and require access to `/run/lock/ovh-bench.lock`.

```sh
evidence=evidence/blosc-814
blosc_work=$(mktemp -d)
bash "$evidence/prepare.sh" "$blosc_work"
python3 "$evidence/run.py" controls "$blosc_work" || test "$?" -eq 2
cp "$evidence/author-controls.json" "$evidence/author-native-controls.json" "$blosc_work/"
python3 "$evidence/run.py" sizes "$blosc_work"
python3 "$evidence/run.py" collect "$blosc_work"
python3 "$evidence/run.py" report "$blosc_work" "$blosc_work"
python3 "$evidence/run.py" report-sizes "$blosc_work" "$blosc_work"
```

The original ratio control returns 2 on the pinned builds because their ratios differ from the historical versions. The `collect` phase checks the exact historical chunk hashes, pinned build and input identity, and the allowed ratio differences defined in the preregistration. It checks A/A first and acquires the shared lock for each timed cell. A repeat invocation skips accepted cells in `receipts.jsonl`.

Reproduce the historical control with `author_control.py` in a separate Python environment with `numpy==1.26.4`, `blosc==1.11.4` and `blosc2==4.14.1`. The script emits chunk bytes, chosen blocks and SHA-256 values without starting a timer. To regenerate the tables from saved evidence, use `$evidence` as the first directory argument to the two report commands. `report-checkpoint` can render admitted cells while the full grid is pending. [Controls](CONTROLS.md) · [Results](RESULTS.md)
