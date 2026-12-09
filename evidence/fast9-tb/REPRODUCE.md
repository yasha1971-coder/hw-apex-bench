# Reproduce HW-FAST9-1

The scripts use ace-core CPU0 and the shared `~/yasha-context/tools/bench-lock`
wrapper. Supply the checked Silesia reference tar and the existing v3 penalty-4
archive. Their hashes are recorded in [CALIBRATION.md](CALIBRATION.md).

Pin the source checkout and required submodules in an empty work directory.

```bash
evidence=/absolute/path/to/hw-apex-bench/evidence/fast9-tb
work=/absolute/path/to/empty/work
source=/absolute/path/to/silesia.ref.tar
penalty4=/absolute/path/to/silesia-distance-4
mkdir -p "$work"
git clone --no-checkout --filter=blob:none https://github.com/powturbo/TurboBench.git "$work/tb"
git -C "$work/tb" fetch --depth=1 origin 70106b90bc7c6ad4932af3979f04edf6b3ab5075
git -C "$work/tb" switch --detach 70106b90bc7c6ad4932af3979f04edf6b3ab5075
git -C "$work/tb" submodule update --init --recursive --depth=1 -- \
    aceapex lib libbsc misa77 lz4 zlib zstd zxc Turbo-Range-Coder Turbo-Run-Length-Encoding
git -C "$work/tb/aceapex" fetch --depth=1 origin 67135781487416877458ef5bf73f7eb0e5d4205f
git -C "$work/tb/aceapex" switch --detach 67135781487416877458ef5bf73f7eb0e5d4205f
```

Use GCC, CMake, GNU make and NASM. The local build looked up NASM in
`$work/tools/usr/bin` before using the system path. The robot builds a larger
plugin set. Here `RUST=0` excludes unused Rust plugins, and `CG=gcc` builds
the supporting TurboRC library on ace-core. The ACEAPEX, misa77, zstd and lz4
recipes remain the pinned upstream recipes. The only TurboBench source edit
allows ACEAPEX levels 8 and 9 in the registry. It leaves the codec calls intact.

```bash
mkdir -p "$work/frozen"
git -C "$evidence/../.." archive c7855cdb14ae1b96951c2771b715f3ab96f2cb9b \
    evidence/fast2-step0/run.py evidence/fast2-step3/benchmark_buffer.h |
    tar -x -C "$work/frozen"
bash "$evidence/build-tb.sh" "$work/tb" "$work"
bash "$evidence/build-paired.sh" "$work/tb" \
    "$work/frozen/evidence/fast2-step3/benchmark_buffer.h" "$source" "$penalty4" "$work"
bash "$evidence/run-suite.sh" "$work/tb" "$source" \
    "$work/frozen/evidence/fast2-step0/run.py" "$work"
python3 "$evidence/summarize-paired.py" "$work/paired.jsonl"
```

The actual run started the independent paired job while TurboBench was being
built. The suite coordinator waited for that job and reused its accepted
observations. The two harnesses have separate timing receipts.
