#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C OMP_NUM_THREADS=1

work=$(realpath -- "$1")
source=$(realpath -- "$2")
evidence=$(dirname -- "$(realpath -- "$0")")
lock="$HOME/yasha-context/tools/bench-lock"
cd "$work"
mkdir -p grid
printf 'a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2  %s\n' "$source" | sha256sum -c --status
g++ -std=c++20 -O3 -march=haswell -DNDEBUG -Wall -Wextra "$evidence/encode.cpp" -o dense-encode
g++ -std=c++20 -O1 -g -march=haswell -fsanitize=address,undefined -fno-omit-frame-pointer \
    "$evidence/encode.cpp" -o dense-edges
{
    uname -sr
    g++ -dumpfullversion -dumpversion
    printf '%s\n' '-std=c++20 -O3 -march=haswell -DNDEBUG'
    sha256sum dense-encode dense-edges
} >toolchain.txt

bash "$lock" --timeout 7200 --who HW-DENSE-1-edges -- \
    taskset -c 0 ./dense-edges --self-test >edges.txt 2>edges.stderr
bash "$lock" --timeout 7200 --who HW-DENSE-1-release-edges -- \
    taskset -c 0 ./dense-encode --self-test >release-edges.txt 2>release-edges.stderr
cmp -- edges.txt release-edges.txt
touch edges.ok

for window in 16 4 1; do
    for penalty in 0 1 2; do
        key="w${window}-p${penalty}"
        if [[ -f grid/$key.ok ]]; then continue; fi
        bash "$lock" --timeout 7200 --who "HW-DENSE-1-$key" -- \
            taskset -c 0 ./dense-encode "$source" "grid/$key.archive" "$window" "$penalty" \
            >"grid/$key.json" 2>"grid/$key.progress"
        [[ $(jq -er '.byte_equal and (.bytes > 0)' "grid/$key.json") == true ]]
        [[ $(jq -er .bytes "grid/$key.json") -eq $(stat -c %s -- "grid/$key.archive") ]]
        sha256sum "grid/$key.archive" >"grid/$key.sha256"
        touch "grid/$key.ok"
        printf '%s ' "$key"
        cat "grid/$key.json"
    done
done
touch grid.ok
