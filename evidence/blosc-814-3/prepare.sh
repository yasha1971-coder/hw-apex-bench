#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 3 ]]; then
    printf 'usage: prepare.sh BLOSC_814_WORK BLOSC_814_2_WORK NEW_WORK\n' >&2
    exit 2
fi
here=$(cd -- "$(dirname -- "$0")" && pwd)
prior=$(realpath -- "$1")
followup=$(realpath -- "$2")
mkdir -p -- "$3"
work=$(realpath -- "$3")
pin=cb757a7ce9bf09941eee73001f8b8aad6b40b3e3
if [[ ! -d "$work/src/.git" ]]; then
    git init -q "$work/src"
    git -C "$work/src" remote add origin https://github.com/Blosc/c-blosc2.git
    git -C "$work/src" fetch -q --depth=1 origin "$pin"
    git -C "$work/src" checkout -q --detach FETCH_HEAD
fi
[[ $(git -C "$work/src" rev-parse HEAD) == "$pin" ]]
while read -r name commit; do
    [[ $(git -C "$prior/$name" rev-parse HEAD) == "$commit" ]]
done <<'PINS'
src1 616f4b7343a8479f7e71dd3d7025bd92c9a6bbd0
src2 34faca6d03c37e5ec851eb8724282685589ed69e
lz4 aa4647fad575d01a874aaaadcdbe8e6a40e072f5
zstd 916e8e70b33317d469a41ee837e47317807815c8
PINS
mapfile -t previous < "$followup/libraries"
diff -u "$followup/library-sha256.txt" <(sha256sum "${previous[@]}" | cut -d' ' -f1)
cmake -S "$work/src" -B "$work/build" -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED=ON -DBUILD_STATIC=OFF \
    -DBUILD_TESTS=OFF -DBUILD_FUZZERS=OFF -DBUILD_BENCHMARKS=OFF -DBUILD_EXAMPLES=OFF -DDEACTIVATE_ZLIB=ON \
    -DPREFER_EXTERNAL_LZ4=OFF -DPREFER_EXTERNAL_ZSTD=OFF -DBUILD_PLUGINS=ON -DBLOSC_ENABLE_ZFP=OFF \
    -DBLOSC_DEPENDENCY_MODE=BUNDLED "-DBLOSC_LZ4_SOURCE_DIR=$prior/lz4" "-DBLOSC_ZSTD_SOURCE_DIR=$prior/zstd" \
    > "$work/configure.log" 2>&1
cmake --build "$work/build" --parallel 3 > "$work/build.log" 2>&1
printf '%s\n' "${previous[@]}" "$(realpath "$work/build/blosc/libblosc2.so")" > "$work/libraries"
mapfile -t installed < "$work/libraries"
sha256sum "${installed[@]}" | cut -d' ' -f1 > "$work/library-sha256.txt"
cc -O3 -std=c11 -Wall -Wextra -Werror -I"$work/src/include" "$here/bench.c" -ldl -o "$work/bench"
ln -sfn "$prior/input-1MiB-u2.bin" "$work/seed0.bin"
ln -sfn "$followup/terrain-4MiB-i2.bin" "$work/terrain.bin"
python3 "$here/release_followup.py" "$work" verify
