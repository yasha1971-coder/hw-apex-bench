# Reproduce HW-DENSE-1

Use the exact Silesia tar in [CALIBRATION.md](CALIBRATION.md), GCC 11.4,
the single-core ace-core runner and the shared OVH-BENCH wrapper.
The source release for the baseline library follows
[HW-FAST9-1](https://github.com/yasha1971-coder/hw-apex-bench/tree/fcee545cbcaa14ca2f28b147e88e05ce14ff8076/evidence/fast9-tb).
The 3/5/6 reference archives follow
[FAST-2 step 1](https://github.com/yasha1971-coder/hw-apex-bench/tree/a6f01e7d70b6ffc779fd10153c6d565487beeaef/evidence/fast2-step1).
The bench script generates and checks 11 and 13 with the same
pinned misa77 library used to decode all five reference points.

~~~bash
evidence=/absolute/path/to/hw-apex-bench/evidence/dense-1
work=/absolute/path/to/empty/dense-work
source=/absolute/path/to/silesia.ref.tar
fast9=/absolute/path/to/hw-fast9-1/working-directory
old_archives=/absolute/path/to/fast2-step1/archives
mkdir -p "$work"
bash "$evidence/grid.sh" "$work" "$source"
bash "$evidence/build-bench.sh" "$work" "$fast9/tb" \
    "$fast9/frozen/evidence/fast2-step3/benchmark_buffer.h" "$source"
python3 "$evidence/measure.py" "$work" "$source" \
    "$fast9/frozen/evidence/fast2-step0/run.py" "$old_archives"
~~~

The encoder follows the hash-chain and repeat-state approach of
TRINITY's xqbpb estimator at 'de9a4d1003763bb92aa130f9c343534409836587'.
It has no reference to code from misa77. A 32 MiB frame contains
up to 32 one-MiB parse segments. The hash and repeat state persist
between segments inside a frame. Match discovery tests up to 64 prior
sources per position. Literal transitions price a byte plus 1/15
of a command. Match transitions price a command, offset width,
token penalty, and one quarter of the penalty for each distance
tier exceeded. The archive byte count then uses real command
frequencies, offset widths and escape costs.

The encoder validates sources and decodes the actual wire archive
into a canary-guarded output buffer before counting a grid entry.
The benchmark starts after the size gate with the same decoder in a
separate paired executable. A/A, D selection and confirmation follow
[CALIBRATION.md](CALIBRATION.md). [Wire layout](FORMAT.md)
