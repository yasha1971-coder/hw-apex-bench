#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C OMP_NUM_THREADS=1

work=$(realpath -- "$1")
source=$(realpath -- "$2")
stock=$(realpath -- "$3")
tb=$(realpath -- "$4")
libsais=$(realpath -- "$5")
here=$(dirname -- "$(realpath -- "$0")")
cd "$work"

printf 'a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2  %s\n' "$source" | sha256sum -c --status
printf '11da37c0360053829c6fa8531e104ec5225d006f0b36c72b022ec296a9d865ec  %s\n' "$stock" | sha256sum -c --status
[[ $(git -C "$tb/aceapex" rev-parse HEAD) == 67135781487416877458ef5bf73f7eb0e5d4205f ]]
{
    uname -sr
    gcc -dumpfullversion -dumpversion
    git -C "$tb/aceapex" rev-parse HEAD
    git -C "$libsais" rev-parse HEAD
    sha256sum "$tb/build/aceapex/src/aceapex_api.o" "$libsais/src/libsais.c"
} >toolchain.txt

gcc -O3 -march=haswell -I"$libsais/include" -c "$libsais/src/libsais.c" -o libsais.o
g++ -std=c++20 -O3 -march=haswell -Wall -Wextra -I"$libsais/include" "$here/parse.cpp" libsais.o -o parse
g++ -std=c++17 -O3 -march=haswell -static -I"$tb/aceapex/src" "$here/verify.cpp" \
    "$tb/build/aceapex/src/aceapex_api.o" "$tb/build/zstd/libzstd.a" \
    "$tb/zstd/lib/decompress/huf_decompress_amd64.S" -pthread -lrt -o verify

./parse --self-test >self-test.txt
sha256sum parse verify libsais.o >binaries.sha256
bash "$HOME/yasha-context/tools/bench-lock" --timeout 7200 --who HW-MISA5-1-byte-optimum -- \
    bash -c '
        set -e
        { date -u; cat /proc/loadavg; nproc; } >probe-start.txt
        taskset -c 0 ./parse "$1" "$2" optimal.archive 1024 5 0 >optimal.json 2>progress.log
        taskset -c 0 ./verify "$1" optimal.archive >roundtrip.txt
        { date -u; cat /proc/loadavg; nproc; } >probe-end.txt
    ' _ "$source" "$stock"
sha256sum optimal.archive >archive.sha256
touch probe.ok
