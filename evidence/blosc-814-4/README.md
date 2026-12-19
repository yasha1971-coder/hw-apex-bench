# Reproduce BLOSC-814-4

The primary data are the exact seed-0 1/16 MiB u16 buffers and signed-16-bit terrain 4 MiB from the [original](https://github.com/yasha1971-coder/hw-apex-bench/tree/93a01616eb63ca91ab9d3af624f91d4e1f80ca83/evidence/blosc-814), [follow-up](https://github.com/yasha1971-coder/hw-apex-bench/tree/793e690e7cb85dbf7d92f239fcd25229dee202de/evidence/blosc-814-2) and [3.9.1 rerun](https://github.com/yasha1971-coder/hw-apex-bench/tree/3aed78c2b6c2b4916437afa6853ff1289a406f1b/evidence/blosc-814-3). The remaining ten buffers derive from the same RNG stream and the same [N46E007 terrain tile](https://elevation-tiles-prod.s3.amazonaws.com/skadi/N46/N46E007.hgt.gz). Their identities and window geometry are in `inputs.json` and `make_inputs.py`.

On Linux, set `PRIOR` to the earlier BLOSC-814 directory containing the pinned `lz4`, `zstd` source checkouts and `input-{1,16}MiB-u2.bin`. Set `FOLLOWUP` to the directory containing the pinned `N46E007.hgt.gz` and `terrain-4MiB-i2.bin`. Use a fresh `WORK` directory for a new run. On the measured host, CPU0 and the shared `bench-lock` wrapper were available.

```bash
HERE=$(realpath evidence/blosc-814-4)
mkdir -p "$WORK"
bash "$HERE/prepare.sh" "$PRIOR" "$FOLLOWUP" "$WORK"
cc -O3 -std=c11 -Wall -Wextra -Werror -I"$WORK/source/include" \
  "$HERE/bench.c" -L"$WORK/build/blosc" -Wl,-rpath,"$WORK/build/blosc" -lblosc2 -o "$WORK/bench"
sha256sum "$WORK/bench" "$WORK/build/blosc/libblosc2.so" "$WORK/inputs.json" "$HERE/run.py"
```

The exact measured machine passport is `passport.json`. A new build requires a new local passport with the actual compiler/flags, hardware, dependencies, `binary_sha256` (`bench`, `libblosc2`), `inputs_sha256`, and `runner_source_sha256` before timing. `prepare.sh` records the build log, CMake arguments, compiler commands and input manifest. The runner checks these binary and input digests before each phase and refuses an altered resumed identity. Keep the original measured passport and results intact.

```bash
python3 "$HERE/run.py" "$WORK" aa --group 1
python3 "$HERE/run.py" "$WORK" negative
python3 "$HERE/run.py" "$WORK" grid
python3 "$HERE/reduce.py" "$WORK" "$WORK/reduced"
```

The predeclared A/A and negative controls must pass before grid collection. Every timing cell acquires/releases `/run/lock/ovh-bench.lock` via the common `bench-lock` script. The runner retains all attempts and skips completed CLEAN cells. `reduce.py` uses exact fractional rates for gates, and generates the table only when the complete accepted inventory is present. For reproducing the already recorded table from bundled data, use Python 3.10+:

```bash
python3 evidence/blosc-814-4/reduce.py evidence/blosc-814-4 /tmp/blizz-recomputed
cmp evidence/blosc-814-4/results.csv /tmp/blizz-recomputed/results.csv
cmp evidence/blosc-814-4/RESULTS.md /tmp/blizz-recomputed/RESULTS.md
```

The upstream C-Blosc2 tag is unchanged, and compiled under its BSD-3-Clause license. All times and bytes belong to the precise local build and CPU in the passport.
