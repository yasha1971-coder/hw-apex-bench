#!/usr/bin/env bash
set -euo pipefail

# The dependency source trees and tile are retained from BLOSC-814-1/2.
[[ $# == 3 ]] || { echo 'usage: prepare.sh PRIOR_814 PRIOR_814_2 WORK' >&2; exit 2; }
here=$(cd -- "$(dirname -- "$0")" && pwd)
prior=$(realpath -- "$1")
followup=$(realpath -- "$2")
work=$(realpath -- "$3")
[[ -d $work && ! -e $work/source && ! -e $work/build ]]
source=$work/source
build=$work/build
pin=b04e42ed53e432a4cb0834dbb12cd939b030f3f2
tag=d8a15c2640b9a177f71902d172d48211b2f87dc5
lz4=aa4647fad575d01a874aaaadcdbe8e6a40e072f5
zstd=916e8e70b33317d469a41ee837e47317807815c8
for dependency in lz4 zstd; do
  [[ $(git -C "$prior/$dependency" rev-parse HEAD) == "${!dependency}" ]]
  [[ -z $(git -C "$prior/$dependency" status --porcelain --untracked-files=no) ]]
done

git init -q "$source"
git -C "$source" remote add origin https://github.com/Blosc/c-blosc2.git
git -C "$source" fetch --depth=1 origin tag v3.10.0
[[ $(git -C "$source" rev-parse refs/tags/v3.10.0) == "$tag" ]]
[[ $(git -C "$source" rev-parse 'refs/tags/v3.10.0^{commit}') == "$pin" ]]
git -C "$source" checkout --detach "$pin"
[[ -z $(git -C "$source" status --porcelain --untracked-files=no) ]]

cmake_args=(
  -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED=ON -DBUILD_STATIC=OFF
  -DBUILD_TESTS=OFF -DBUILD_FUZZERS=OFF -DBUILD_BENCHMARKS=OFF -DBUILD_EXAMPLES=OFF
  -DDEACTIVATE_ZLIB=ON -DPREFER_EXTERNAL_LZ4=OFF -DPREFER_EXTERNAL_ZSTD=OFF
  -DBUILD_PLUGINS=ON -DBLOSC_ENABLE_ZFP=OFF -DBLOSC_DEPENDENCY_MODE=BUNDLED
  "-DBLOSC_LZ4_SOURCE_DIR=$prior/lz4" "-DBLOSC_ZSTD_SOURCE_DIR=$prior/zstd"
  -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
)
printf '%s\n' "${cmake_args[@]}" > "$work/cmake-args.txt"
timeout --kill-after=20s 7200s bash -c 'cmake -S "$1" -B "$2" "${@:3}" && cmake --build "$2" --parallel 2 --verbose' bash "$source" "$build" "${cmake_args[@]}" > "$work/build.log" 2>&1
[[ -z $(git -C "$source" status --porcelain --untracked-files=no) ]]
for dependency in lz4 zstd; do [[ -z $(git -C "$prior/$dependency" status --porcelain --untracked-files=no) ]]; done
[[ -s $build/compile_commands.json ]]
grep -Fq "$prior/lz4/" "$build/compile_commands.json"
grep -Fq "$prior/zstd/" "$build/compile_commands.json"
libdir=$build/blosc
[[ -e $libdir/libblosc2.so ]]
{
  printf 'tag=v3.10.0\ntag_object=%s\nsource=%s\nlz4=%s\nzstd=%s\n' "$tag" "$pin" "$lz4" "$zstd"
  cmake --version | head -1
  cc --version | head -1
  uname -srmo
  lscpu
  cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || true
  cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_max_freq 2>/dev/null || true
  sha256sum "$libdir/libblosc2.so"
} > "$work/build-passport.txt"
python3 "$here/make_inputs.py" "$prior" "$followup" "$work"
printf 'BUILD_AND_INPUTS_PASS\n'
