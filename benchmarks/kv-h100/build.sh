#!/usr/bin/env bash
set -euo pipefail

here=$(cd -- "$(dirname -- "$0")" && pwd)
out=$1
mkdir -p "$out"
out=$(cd -- "$out" && pwd)
export PATH=/usr/local/cuda/bin:$PATH
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq ca-certificates curl g++ git libgoogle-glog-dev libzstd-dev \
  make openssl python3 python3-venv unzip

source="$out/source"
codec_commit=81c68627b74cc93283bafff11aee49c635f5bb01
git init -q "$source"
git -C "$source" fetch -q --depth=1 https://github.com/yasha1971-coder/aceapex.git "$codec_commit"
git -C "$source" checkout -q --detach FETCH_HEAD
[[ $(git -C "$source" rev-parse HEAD) == "$codec_commit" ]]
# ACEAPEX_CLI enables AX_PROFILE and ACEAPEX_BS at this pinned revision.
make -C "$source" -j4 aceapex
cp "$source/aceapex" "$out/aceapex"
g++ -std=c++17 -O3 -march=native -shared -fPIC -I"$source/src" \
  -I"$source/third_party/libsais/include" "$source/src/aceapex_api.cpp" -lzstd -pthread -o "$out/libaceapex.so"
nvcc -O3 -std=c++17 -arch=sm_90 -I"$source/src" -I"$here/../gpu-vram" \
  "$here/ace_kv.cu" "$source/src/aceapex_gpu_lib.cu" "$source/src/aceapex_gpu_abi.cpp" -o "$out/ace_kv"

dietgpu="$out/dietgpu"
dietgpu_commit=a4d70a14066d2c3e5fe1849b3723e4cd423eee7e
git init -q "$dietgpu"
git -C "$dietgpu" fetch -q --depth=1 https://github.com/facebookresearch/dietgpu.git "$dietgpu_commit"
git -C "$dietgpu" checkout -q --detach FETCH_HEAD
[[ $(git -C "$dietgpu" rev-parse HEAD) == "$dietgpu_commit" ]]

wheel="$out/nvcomp-native.whl"
url=https://files.pythonhosted.org/packages/d5/a5/eef13e7adb6cbe4180aa171a55b29018ab67e2889999fd162a2410681e1e/nvidia_libnvcomp_cu13-6.1.0.15-py3-none-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl
curl -fLsS --retry 3 --connect-timeout 15 --max-time 240 "$url" -o "$wheel"
printf '%s  %s\n' b31fb4cce395ecb0dcf33be08735e9efc37df780112626c15bbd15522a10ecf0 "$wheel" | sha256sum -c -
python3 -m zipfile -e "$wheel" "$out/nvcomp"
nv="$out/nvcomp/nvidia/libnvcomp"

# These are DietGPU's gpu_ans and dietgpu_utils targets. Compile them directly
# to avoid upstream CMake's Torch dependency and physical GPU detection.
nvcc -O3 -std=c++17 -arch=sm_90 -I"$dietgpu" -I"$nv/include" \
  "$here/../kv-cache/kvgpu.cu" \
  "$dietgpu/dietgpu/ans/GpuANSDecode.cu" "$dietgpu/dietgpu/ans/GpuANSEncode.cu" "$dietgpu/dietgpu/ans/GpuANSInfo.cu" \
  "$dietgpu/dietgpu/utils/DeviceUtils.cpp" "$dietgpu/dietgpu/utils/StackDeviceMemory.cpp" \
  -L"$nv/lib64" -l:libnvcomp.so.6 -lglog -Xcompiler -pthread \
  -Xlinker '-rpath=$ORIGIN/nvcomp/nvidia/libnvcomp/lib64' -o "$out/kvgpu"

# Check linkage without calling a GPU or initializing the CUDA runtime.
linked=$(ldd "$out/kvgpu")
if [[ $linked != *"libnvcomp.so.6 => $nv/lib64/libnvcomp.so.6"* || $linked == *"not found"* ]]; then
  printf '%s\n' "$linked" >&2
  exit 1
fi
{
  printf 'aceapex=%s\ndietgpu=%s\nnvcomp=%s\n' "$codec_commit" "$dietgpu_commit" 6.1.0.15
  g++ --version | sed -n '1p'
  nvcc --version
  dpkg-query -W libgoogle-glog-dev libzstd-dev
} > "$out/build-versions.txt"

python3 - "$out/fixture.frames" <<'PY'
import pathlib
import random
import sys

pathlib.Path(sys.argv[1]).write_bytes(random.Random(31415).randbytes(3 * 131072))
PY
AX_PROFILE=open ACEAPEX_BS=16384 "$out/aceapex" c --level 12 --threads 1 \
  --in "$out/fixture.frames" --out "$out/fixture.aet"
"$out/aceapex" d --threads 1 --in "$out/fixture.aet" --out "$out/fixture.restored"
cmp "$out/fixture.frames" "$out/fixture.restored"
python3 - "$out/fixture.aet" <<'PY'
from pathlib import Path
import struct
import sys

with Path(sys.argv[1]).open("rb") as archive:
    magic, version, size, block_size, blocks = struct.unpack("<8sIQII", archive.read(28))
if (magic, version, size, block_size, blocks) != (b"ACEPX2\0\0", 2, 3 * 131072, 16384, 24):
    raise SystemExit(f"Unexpected ACEAPEX fixture geometry: {magic!r}, {version}, {size}, {block_size}, {blocks}")
PY
python3 "$here/kv_cpu_pack.py" "$out/fixture.frames" "$out/fixture.pack" --build "$out" > "$out/fixture.cpu.jsonl"
