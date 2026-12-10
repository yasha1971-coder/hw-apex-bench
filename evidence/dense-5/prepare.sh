#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C

work=$(realpath -- "$1")
cd -- "$work"
tb="$HOME/hw-fast9-tb-20261209"
source="$HOME/hw-crown3a-3-final-retry-20261129-01/silesia.ref.tar"
reference="$HOME/hw-fast2-step1-20261208/archives/silesia-misa6"
[[ $(git -C "$tb/tb/misa77" rev-parse HEAD) == 8abad1d7ef6ba3a2ebac0277654f512f3334e017 ]]
printf 'a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2  %s\n7a02e62201488e8ead9d1b8c933058cf6f6afa0be7ff0829fc210d710e1114d6  %s\n' \
    "$source" "$reference" >inputs.sha256
python3 make-tables.py codebooks.csv heavy-tables.inc
python3 make-bench.py bench.cpp bench-adapter2.py paired.cpp
g++ -std=c++20 -O3 -g -DNDEBUG -march=haswell -static -I"$tb/frozen/evidence/fast2-step3" \
    -I"$tb/tb/misa77/include" paired.cpp "$tb/tb/build/misa77/libmisa77.a" -pthread -lrt -o bench-heavy
sha256sum bench-heavy codebooks.csv heavy-tables.inc >build.sha256
{
    uname -sr
    g++ -dumpfullversion -dumpversion
    perf --version
    sed -n '/^model name/ {p;q;}' /proc/cpuinfo
} >toolchain.txt
bash "$HOME/yasha-context/tools/bench-lock" --timeout 7200 --who HW-DENSE-5-input-hashes -- sha256sum -c inputs.sha256
