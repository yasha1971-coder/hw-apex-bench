#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C OMP_NUM_THREADS=1
work=$(realpath -- "$1")
tb=$(realpath -- "$2")
header=$(realpath -- "$3")
source=$(realpath -- "$4")
evidence=$(dirname -- "$(realpath -- "$0")")
cd "$work"
test -f grid.ok
if ! jq -se 'any(.[]; .bytes * 100 < 211947520 * 34)' grid/*.json >/dev/null; then
    printf 'BYTES STOP\n' >density-gate.txt
    exit 0
fi
[[ $(git -C "$tb/misa77" rev-parse HEAD) == 8abad1d7ef6ba3a2ebac0277654f512f3334e017 ]]
mkdir -p refs
g++ -std=c++20 -O3 -DNDEBUG -march=haswell -static \
    -I"$(dirname -- "$header")" -I"$tb/misa77/include" \
    "$evidence/bench.cpp" "$tb/build/misa77/libmisa77.a" -pthread -lrt -o dense-bench
sha256sum dense-bench >bench.sha256
for level in 11 13; do
    if [[ -f refs/misa$level.ok ]]; then continue; fi
    bash "$HOME/yasha-context/tools/bench-lock" --timeout 7200 --who "HW-DENSE-1-misa$level-archive" -- \
        taskset -c 0 ./dense-bench prepare "$source" "refs/misa$level.archive" "$level" >"refs/misa$level.roundtrip"
    sha256sum "refs/misa$level.archive" >"refs/misa$level.sha256"
    touch "refs/misa$level.ok"
done
touch bench.ok
