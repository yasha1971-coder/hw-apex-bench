#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C GIT_TERMINAL_PROMPT=0
here=$(cd -- "$(dirname -- "$0")" && pwd)
work=$(realpath -m -- "${1:?usage: prepare.sh WORK}")
mkdir -p "$work"

checkout() {
    local path=$1 remote=$2 commit=$3
    if [[ ! -d "$path/.git" ]]; then
        git init -q "$path"
        git -C "$path" fetch -q --depth=1 "$remote" "$commit"
        git -C "$path" checkout -q --detach FETCH_HEAD
    fi
    [[ $(git -C "$path" rev-parse HEAD) == "$commit" ]]
    git -C "$path" diff --quiet HEAD
}

checkout "$work/src1" https://github.com/Blosc/c-blosc.git 616f4b7343a8479f7e71dd3d7025bd92c9a6bbd0
checkout "$work/src2" https://github.com/Blosc/c-blosc2.git 34faca6d03c37e5ec851eb8724282685589ed69e
checkout "$work/lz4" https://github.com/lz4/lz4.git aa4647fad575d01a874aaaadcdbe8e6a40e072f5
checkout "$work/zstd" https://github.com/meta/zstd.git 916e8e70b33317d469a41ee837e47317807815c8
common=(-DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED=ON -DBUILD_STATIC=OFF -DBUILD_TESTS=OFF
        -DBUILD_FUZZERS=OFF -DBUILD_BENCHMARKS=OFF -DBUILD_EXAMPLES=OFF -DDEACTIVATE_ZLIB=ON
        -DPREFER_EXTERNAL_LZ4=OFF -DPREFER_EXTERNAL_ZSTD=OFF)
cmake -S "$work/src1" -B "$work/build1" "${common[@]}" > "$work/configure-v1.log" 2>&1
cmake --build "$work/build1" --parallel 2 > "$work/build-v1.log" 2>&1
cmake -S "$work/src2" -B "$work/build2" "${common[@]}" -DBUILD_PLUGINS=OFF \
    -DBLOSC_DEPENDENCY_MODE=BUNDLED "-DBLOSC_LZ4_SOURCE_DIR=$work/lz4" \
    "-DBLOSC_ZSTD_SOURCE_DIR=$work/zstd" > "$work/configure-v2.log" 2>&1
cmake --build "$work/build2" --parallel 2 > "$work/build-v2.log" 2>&1
git -C "$work/src1" diff --quiet HEAD
git -C "$work/src2" diff --quiet HEAD
cc -O2 -std=c11 -Wall -Wextra -Werror "$here/bench.c" -ldl -o "$work/bench"
lib1=$(realpath "$work/build1/blosc/libblosc.so")
lib2=$(realpath "$work/build2/blosc/libblosc2.so")
test -r "$lib1" && test -r "$lib2"
printf '%s\n' "$lib1" "$lib2" > "$work/libraries"
{
    date -u; uname -a; cc --version; cmake --version; nproc; lscpu
    cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || true
    cat /sys/devices/system/cpu/cpu0/cache/index2/size
} > "$work/host.txt"
{
    printf 'c-blosc %s\nc-blosc2 %s\n' "$(git -C "$work/src1" rev-parse HEAD)" "$(git -C "$work/src2" rev-parse HEAD)"
    (cd "$work"; sha256sum bench "$lib1" "$lib2")
    for dep in "$work/lz4" "$work/zstd"; do
        printf '%s %s\n' "${dep##*/}" "$(git -C "$dep" rev-parse HEAD)"
    done
} > "$work/build-identities.txt"
cat "$work/build-identities.txt"
