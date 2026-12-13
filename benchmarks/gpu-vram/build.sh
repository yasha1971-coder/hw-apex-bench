#!/usr/bin/env bash
set -euo pipefail

bench=$(cd -- "$(dirname -- "$0")" && pwd)
codec_sha=$1
out=$2
[[ $codec_sha =~ ^[a-f0-9]{40}$ ]]
mkdir -p "$out"
out=$(cd -- "$out" && pwd)

export PATH=/usr/local/cuda/bin:$PATH
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq ca-certificates curl g++ git libzstd-dev libhts-dev make pkg-config python3 tabix util-linux

if [[ ! -d $out/aceapex-src/.git ]]; then
  git init -q "$out/aceapex-src"
  git -C "$out/aceapex-src" remote add origin https://github.com/yasha1971-coder/aceapex.git
  git -C "$out/aceapex-src" fetch --no-tags --depth=1 origin "$codec_sha"
  git -C "$out/aceapex-src" checkout --detach FETCH_HEAD
fi
[[ $(git -C "$out/aceapex-src" rev-parse HEAD) == "$codec_sha" ]]
[[ -z $(git -C "$out/aceapex-src" status --porcelain --untracked-files=no) ]]

make -C "$out/aceapex-src" -j4 aceapex
cp "$out/aceapex-src/aceapex" "$out/aceapex"
nvcc -O3 -std=c++17 -arch=sm_90 -I"$out/aceapex-src/src" \
  "$bench/ace_gpu.cu" "$out/aceapex-src/src/aceapex_gpu_lib.cu" \
  "$out/aceapex-src/src/aceapex_gpu_abi.cpp" -o "$out/ace_gpu"
{
  printf 'aceapex_commit=%s\n' "$codec_sha"
  g++ --version | sed -n '1p'
  nvcc --version
  dpkg-query -W libzstd-dev libhts-dev tabix
} > "$out/build-versions.txt"

printf 'CAE GPU tiny check\n%.0s' {1..512} > "$out/fixture.bin"
python3 "$bench/cpu.py" "$out/aceapex" "$out/fixture.bin" "$out/unused.jsonl" --smoke
AX_PROFILE=open "$out/aceapex" c --level 1 --threads 1 --in "$out/fixture.bin" --out "$out/fixture.aet"
"$out/aceapex" d --threads 1 --in "$out/fixture.aet" --out "$out/fixture.restored"
cmp "$out/fixture.bin" "$out/fixture.restored"
