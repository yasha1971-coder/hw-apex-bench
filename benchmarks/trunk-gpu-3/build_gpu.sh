#!/usr/bin/env bash
set -euo pipefail

bench=$(cd -- "$(dirname -- "$0")" && pwd)
codec_sha=$1
out=$2
[[ $codec_sha == 90f1879e90b5d2d46bc6076fc5f1bd6037d92878 ]]
mkdir -p "$out"
out=$(cd -- "$out" && pwd)

export PATH=/usr/local/cuda/bin:$PATH
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq ca-certificates curl g++ git libssl-dev libzstd-dev make pkg-config python3 util-linux

checkout() {
  local url=$1 commit=$2 dir=$3
  if [[ ! -d $dir/.git ]]; then
    git init -q "$dir"
    git -C "$dir" fetch --no-tags --depth=1 "$url" "$commit"
    git -C "$dir" checkout --detach FETCH_HEAD
  fi
  [[ $(git -C "$dir" rev-parse HEAD) == "$commit" ]]
  [[ -z $(git -C "$dir" status --porcelain --untracked-files=no) ]]
}
zstd_pin=916e8e70b33317d469a41ee837e47317807815c8
checkout https://github.com/yasha1971-coder/aceapex.git "$codec_sha" "$out/aceapex-src"
checkout https://github.com/facebook/zstd.git "$zstd_pin" "$out/zstd-src"
make -C "$out/aceapex-src" -j4 ZSTD_SRC="$out/zstd-src" aceapex
cp "$out/aceapex-src/aceapex" "$out/aceapex"

nv_wheel="$out/nvcomp-native.whl"
nv_url=https://files.pythonhosted.org/packages/b7/20/e025aa3fa2ee33ee6a4871aa5a9e10b05472913adaff649ba21f2c98291d/nvidia_libnvcomp_cu12-5.3.0.16-py3-none-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl
curl -fLSs --retry 3 --max-time 240 "$nv_url" -o "$nv_wheel"
printf '%s  %s\n' 535944be2e37ead56ad1ef80e9dd58a3126fc2ccf238ddffc9d1cb7a48f5300a "$nv_wheel" | sha256sum -c -
python3 -m zipfile -e "$nv_wheel" "$out/nvcomp"
nv="$out/nvcomp/nvidia/libnvcomp"

# Use the released GPU library target and nvCOMP 5 ABI, without changing its source.
make -C "$out/aceapex-src" -j4 GPU_ARCH=-arch=sm_90 NVCOMP="$nv" gpu-lib
src="$out/aceapex-src"
nvcc -O3 -std=c++17 -arch=sm_90 -I"$src/src" \
  "$bench/arch3_gpu.cu" -L"$src" -Xlinker "-rpath=$src" -laceapex_gpu \
  -L"$nv/lib64" -Xlinker "-rpath=$nv/lib64" -l:libnvcomp.so.5 -lzstd -lcrypto -o "$out/arch3_gpu"
nvcc -O3 -std=c++17 -arch=sm_90 -I"$nv/include" \
  "$bench/trunk_nv_gpu.cu" -L"$nv/lib64" -Xlinker "-rpath=$nv/lib64" -l:libnvcomp.so.5 -lcrypto -o "$out/trunk_nv_gpu"

{
  printf 'aceapex_commit=%s\nzstd_commit=%s\nnvcomp_version=%s\n' "$codec_sha" "$zstd_pin" 5.3.0.16
  printf 'aceapex_version=%s\n' "$(awk '$2=="ACEAPEX_VERSION_STRING" {gsub(/"/, "", $3); print $3}' "$src/src/aceapex.h")"
  printf 'CPU archive flags: c --level 12 --threads 1; clean env; six profiles per encode_archives.sh; make ZSTD_SRC=<pinned-zstd> aceapex\n'
  printf 'GPU flags: make GPU_ARCH=-arch=sm_90 NVCOMP=<pinned-nvcomp5> gpu-lib; nvcc -O3 -std=c++17 -arch=sm_90\n'
  printf 'GPU plan flags: ACEAPEX_GPU_VALIDATE_ZSTD outside timer; flags=0 verified / NO_VERIFY=2 unverified; range has no global hash verification; wall clock to stream synchronization\n'
  g++ --version | sed -n '1p'
  nvcc --version
  dpkg-query -W libzstd-dev libssl-dev
  cd "$out"
  sha256sum aceapex arch3_gpu trunk_nv_gpu aceapex-src/libaceapex_gpu.so.1 nvcomp/nvidia/libnvcomp/lib64/libnvcomp.so.5
} > "$out/build-versions.txt"

python3 - "$out/fixture.bin" <<'PY'
import random
import sys
from pathlib import Path
r = random.Random(20261218)
# Mixed repeated and random DNA sequences produce literals and matches.
pattern = bytes(r.choice(b"ACGTN") for _ in range(12000))
data = (pattern + bytes(r.choice(b"ACGTN") for _ in range(13000))) * 220
Path(sys.argv[1]).write_bytes(data)
PY
mkdir -p "$out/smoke"
bash "$bench/encode_archives.sh" "$out/aceapex" "$out/fixture.bin" "$out/smoke/chr1"
python3 "$bench/validate_archives.py" --ace "$out/aceapex" --chr1 "$out/fixture.bin" --archives "$out/smoke" --output "$out/smoke-cpu-validation.jsonl" --smoke
printf 'TRUNK_GPU3_PREFLIGHT_PASS\n'
