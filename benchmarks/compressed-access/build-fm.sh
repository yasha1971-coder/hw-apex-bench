#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
work=$(cd "$1" && pwd)
src=$work/src/sdsl-lite
pin=0546faf0552142f06ff4b201b671a5769dd007ad
if [[ ! -d "$src/.git" ]]; then
    git init -q "$src"
    git -C "$src" remote add origin https://github.com/simongog/sdsl-lite.git
fi
if [[ $(git -C "$src" rev-parse --verify HEAD 2>/dev/null || :) != "$pin" ]]; then
    git -C "$src" fetch -q --depth=1 origin "$pin"
    git -C "$src" checkout -q --detach FETCH_HEAD
fi
[[ $(git -C "$src" rev-parse HEAD) == "$pin" ]]
git -C "$src" submodule update --init --depth=1
[[ $(git -C "$src/external/libdivsufsort" rev-parse HEAD) == 0f24acd8de208464769c782119dacf158647f7ed ]]
compiler=()
if [[ $(uname -s) == Darwin ]]; then
    # SDSL 2.1.1 detects Clang from its executable name on Apple platforms.
    compiler=(-DCMAKE_C_COMPILER=clang -DCMAKE_CXX_COMPILER=clang++
              "-DCMAKE_PROJECT_INCLUDE=$here/sdsl-apple.cmake")
fi
cmake -S "$src" -B "$work/build-sdsl" -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DCMAKE_INSTALL_PREFIX="$work/sdsl-install" "${compiler[@]}"
cmake --build "$work/build-sdsl" --parallel "${BUILD_JOBS:-3}" --target sdsl divsufsort divsufsort64
if [[ ! -e "$work/build-sdsl/lib/libsdsl.a" ]]; then
    printf 'SDSL static library missing\n' >&2
    exit 1
fi
c++ -O3 -std=c++17 -I"$src/include" -I"$work/build-sdsl/external/libdivsufsort/include" \
    "$here/fm_index.cpp" "$work/build-sdsl/lib/libsdsl.a" \
    "$work/build-sdsl/external/libdivsufsort/lib/libdivsufsort.a" \
    "$work/build-sdsl/external/libdivsufsort/lib/libdivsufsort64.a" -o "$work/bin/fm-index"
