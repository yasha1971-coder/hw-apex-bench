# Reproduce HW-FAST9-2

Use the exact binaries and archives from [FAST9-1](../fast9-tb/RESULTS.md)
on ace-core. Supply paths to the FAST9-1 TurboBench checkout, Silesia tar,
existing `archives` subdirectory, and frozen `benchmark_buffer.h`. Scripts
expect the BUS `bench-lock` tool on the host. `run.py` resumes accepted
observations from `observations.jsonl` in its work directory.
Longer timer and prefault commands wait for start load1 below 0.23 to leave
headroom for an update from the benchmark itself. All accepted commands
still require load1 below 0.30 at the end.

```bash
evidence=/absolute/path/to/evidence/fast9-diagnosis
tree=/absolute/path/to/fast9-1/tb
source=/absolute/path/to/silesia.ref.tar
archives=/absolute/path/to/fast9-1/archives
header=/absolute/path/to/frozen/evidence/fast2-step3/benchmark_buffer.h
work=/absolute/path/to/empty/work
mkdir -p "$work"
bash "$evidence/profile.sh" "$tree" "$source" "$work"
mkdir -p "$work/original"
git -C "$evidence/../.." archive cb94edc evidence/fast9-diagnosis/build.sh evidence/fast9-diagnosis/diagnose.cpp |
    tar -x -C "$work/original"
bash "$work/original/evidence/fast9-diagnosis/build.sh" "$tree" "$header" "$work"
bash "$evidence/build.sh" "$tree" "$header" "$work" prefault
python3 "$evidence/run.py" "$work" "$source" "$archives" \
    reference malloc timer joint tuning-auto scalar reference-eager malloc-eager
python3 "$evidence/summarize.py" "$work/observations.jsonl"
```

The TurboBench symbol sample uses an 8 MiB prefix and the exact FAST9-1 ELF.
The two GDB scripts are diagnostic only. On the prefix, `layout.gdb` records
offsets at `bedecomp`. On the full input, `layout-full.gdb` records the first
three large `malloc` returns and exits before compression. Run GDB in a
scratch directory with the input basename and `turbobench.ini` symlinked.
For each, use `bash ~/yasha-context/tools/bench-lock --who HW-FAST9-2-layout --
taskset -c 0 gdb -batch -x SCRIPT --args TB INPUT -C3 -i1,3
-eaceapex,9/misa77,3`, with the corresponding absolute paths.
