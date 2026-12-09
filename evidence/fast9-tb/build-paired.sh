#!/usr/bin/env bash
set -euo pipefail

if (( $# != 5 )); then
    echo 'Usage: build-paired.sh TURBOBENCH_TREE STEP3_HEADER SILESIA PENALTY4_ARCHIVE WORK' >&2
    exit 2
fi
tree=$(realpath -- "$1")
header=$(realpath -- "$2")
source=$(realpath -- "$3")
model=$(realpath -- "$4")
work=$(realpath -- "$5")
here=$(cd -- "$(dirname -- "$0")" && pwd)
mkdir -p "$work/archives"
printf 'a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2  %s\n' "$source" | sha256sum -c --status
printf '73c6199681448ff4332880e7a904531a1448776bcc14589eb400732d78895df2  %s\n' "$model" | sha256sum -c --status

g++ -O3 -DNDEBUG -std=c++17 -march=haswell -static -I"$tree/aceapex/src" -I"$tree/misa77/include" \
    -I"$(dirname "$header")" "$here/paired.cpp" "$tree/build/aceapex/src/aceapex_api.o" \
    "$tree/build/misa77/libmisa77.a" "$tree/build/zstd/libzstd.a" \
    "$tree/zstd/lib/decompress/huf_decompress_amd64.S" -pthread -lrt -o "$work/paired-bench"

{
    for variant in fast9 misa3; do
        temporary=$(mktemp "$work/archives/$variant-XXXXXX")
        bash "$HOME/yasha-context/tools/bench-lock" --who HW-FAST9-1-archive -- \
            taskset -c 0 "$work/paired-bench" prepare "$source" "$temporary" "$variant"
        mv -- "$temporary" "$work/archives/$variant"
    done
} >"$work/roundtrip.tsv"
cmp -- "$model" "$work/archives/fast9"
test "$(stat -c %s "$work/archives/fast9")" -eq 90023179
(
    cd "$work"
    sha256sum paired-bench archives/fast9 archives/misa3
) >"$work/paired.sha256"
