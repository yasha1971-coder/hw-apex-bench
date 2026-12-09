#!/usr/bin/env bash
set -euo pipefail
[[ $# == 3 || ( $# == 4 && $4 == prefault ) ]] || { echo 'Usage: build.sh TURBOBENCH_TREE FAST2_HEADER WORK [prefault]' >&2; exit 2; }
tree=$(realpath -- "$1")
header=$(realpath -- "$2")
work=$(realpath -- "$3")
here=$(cd -- "$(dirname -- "$0")" && pwd)
cd "$tree"
[[ $(git -C aceapex rev-parse HEAD) == 67135781487416877458ef5bf73f7eb0e5d4205f ]]
git -C aceapex diff --quiet HEAD
printf '96abf34a6708a9d4d60b8df89663fb94c50efce7a5ec053f8ec9aeaf18a1787c  build/aceapex/src/aceapex_api.o\n' | sha256sum -c --status
printf '007374d19ac5b960f8fc2ea21855240b3f024718bcb0b92486998815f027085d  build/misa77/libmisa77.a\n' | sha256sum -c --status
link_bench() {
    local object=$1 output=$2
    g++ -O3 -DNDEBUG -std=c++17 -march=haswell -static -Iaceapex/src -Imisa77/include \
        -I"$(dirname "$header")" "$here/diagnose.cpp" "$object" build/misa77/libmisa77.a \
        build/zstd/libzstd.a zstd/lib/decompress/huf_decompress_amd64.S -pthread -lrt -o "$work/$output"
}

if [[ ${4-} == prefault ]]; then
    link_bench build/aceapex/src/aceapex_api.o official-prefault
    ( cd "$work" && sha256sum official-prefault ) >"$work/prefault.sha256"
    exit 0
fi

g++ -O3 -std=c++17 -march=haswell -DXXH_INLINE_ALL -DACEAPEX_ENV_TUNING \
    -Izstd/lib -Iaceapex/src -c aceapex/src/aceapex_api.cpp -o "$work/aceapex_tuning.o"

for name in official tuning; do
    object=build/aceapex/src/aceapex_api.o
    if [[ $name == tuning ]]; then object="$work/aceapex_tuning.o"; fi
    link_bench "$object" "$name"
done
(
    cd "$work"
    sha256sum official tuning aceapex_tuning.o
) >"$work/binaries.sha256"
