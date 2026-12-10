# Reproduce HW-DENSE-2

Use the pinned Silesia (`211947520` B), misa77 6 archive and toolchain in
[CALIBRATION.md](CALIBRATION.md). The dense-1 encoder, wire format and
benchmark envelope come from [`af2270c`][dense1]. Configure the paths in
`run.py` for the location of the frozen FAST-2 runner, Silesia, misa77 6
and `bench-lock` on the test machine. The commands below use the ace-core
layout. `work` must be a fresh directory. The source directories come
from the checked-out branch.

```bash
set -euo pipefail
work=/absolute/path/to/empty/work
repo=/absolute/path/to/hw-apex-bench
base="$repo/evidence/dense-1"
evidence="$repo/evidence/dense-2"
tb="$HOME/hw-fast9-tb-20261209"
source="$HOME/hw-crown3a-3-final-retry-20261129-01/silesia.ref.tar"
misa="$HOME/hw-fast2-step1-20261208/archives/silesia-misa6"
lock="$HOME/yasha-context/tools/bench-lock"
cd "$work"
printf 'a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2  %s\n' "$source" | sha256sum -c
printf '7a02e62201488e8ead9d1b8c933058cf6f6afa0be7ff0829fc210d710e1114d6  %s\n' "$misa" | sha256sum -c
test "$(git -C "$tb/tb/misa77" rev-parse HEAD)" = 8abad1d7ef6ba3a2ebac0277654f512f3334e017
g++ -std=c++20 -O3 -DNDEBUG -march=haswell "$base/encode.cpp" -o dense-encode
bash "$lock" --timeout 3600 --who HW-DENSE-2-baseline -- taskset -c 0 \
    ./dense-encode "$source" base.archive 4 0 >base.json 2>base.log
printf '20edda227e4c2d8d9ca418c71804b3f6a8218522857d80b1dd01246ec196f946  base.archive\n' | sha256sum -c
headers=(-I"$base" -I"$evidence" -I"$tb/frozen/evidence/fast2-step3" -I"$tb/tb/misa77/include")
library="$tb/tb/build/misa77/libmisa77.a"
python3 "$evidence/make-bench.py" "$base/bench.cpp" profile.cpp
g++ -std=c++20 -O3 -g -DNDEBUG -march=haswell -static "${headers[@]}" profile.cpp "$library" -pthread -lrt -o bench-base
g++ -std=c++20 -O3 -march=haswell -I"$base" "$evidence/trace.cpp" -o trace
bash "$lock" --timeout 600 --who HW-DENSE-2-trace -- taskset -c 0 ./trace base.archive >trace.json
python3 "$evidence/run.py" profile .
cp -- "$base/dense.h" dense.h
python3 "$evidence/sample-paths.py" run .
python3 "$evidence/make-bench.py" "$base/bench.cpp" candidates.cpp "$evidence/decoder.h"
g++ -std=c++20 -O3 -g -DNDEBUG -march=haswell -static "${headers[@]}" candidates.cpp "$library" -pthread -lrt -o bench-candidates
g++ -std=c++20 -O1 -g -march=haswell -fsanitize=address,undefined -fno-omit-frame-pointer -no-pie \
    -I"$base" "$evidence/edges.cpp" -o edges-asan
g++ -std=c++20 -O3 -DNDEBUG -march=haswell -I"$base" "$evidence/edges.cpp" -o edges-release
bash "$lock" --timeout 600 --who HW-DENSE-2-edges -- taskset -c 0 bash -c './edges-asan && ./edges-release' >edges.txt
sha256sum bench-base bench-candidates base.archive >artifacts.sha256
python3 "$evidence/run.py" speed .
```

The paired runner reuses the FAST-2 `locked` harness and writes every
attempt to `observations.jsonl`. Tests and timing keep the dense-1 archive
sha256 fixed. The trace replay classifies the original decoder's path by
command. It independently validates the archive with the original decoder
before replaying. Its counts describe path frequency and escape overhead in
the archive. The PMU measures the whole decode interval. A separate
fixed-period cycle capture assigns samples to inline source lines.
Samples on the escape body exclude shared checked-path work and cannot
measure the full causal cost of an escape, including misprediction.

[dense1]: https://github.com/yasha1971-coder/hw-apex-bench/tree/af2270c0f5e3c918bc6035a5f879e75a206b95ec/evidence/dense-1
