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
apt-get install -y -qq ca-certificates curl g++ git libgoogle-glog-dev libzstd-dev libhts-dev make pkg-config python3 tabix util-linux zstd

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
g++ -std=c++17 -O3 -march=native -shared -fPIC -I"$out/aceapex-src/src" \
  -I"$out/aceapex-src/third_party/libsais/include" "$out/aceapex-src/src/aceapex_api.cpp" \
  -lzstd -pthread -o "$out/libaceapex-bench.so"
nvcc -O3 -std=c++17 -arch=sm_90 -I"$out/aceapex-src/src" \
  "$bench/ace_gpu.cu" "$out/aceapex-src/src/aceapex_gpu_lib.cu" \
  "$out/aceapex-src/src/aceapex_gpu_abi.cpp" -o "$out/ace_gpu"
nvcc -O3 -std=c++17 -arch=sm_90 -I"$out/aceapex-src/src" \
  "$bench/ace_cold.cu" "$out/aceapex-src/src/aceapex_gpu_lib.cu" \
  "$out/aceapex-src/src/aceapex_gpu_abi.cpp" -lzstd -o "$out/ace_cold"
nv_wheel="$out/nvcomp-native.whl"
nv_url=https://files.pythonhosted.org/packages/19/55/07b88c347424edba46361691937948e10b2fd9b4a12b6ecfa0a262cf0d8d/nvidia_libnvcomp_cu12-6.0.0.12-py3-none-manylinux_2_24_x86_64.manylinux_2_28_x86_64.whl
curl -fLSs --retry 3 --max-time 240 "$nv_url" -o "$nv_wheel"
printf '%s  %s\n' 9b8210d6ae6ee87ec74ea2fb2868c403c441bac4f3a5c60907e8bc0293297bd1 "$nv_wheel" | sha256sum -c -
python3 -m zipfile -e "$nv_wheel" "$out/nvcomp"
nv="$out/nvcomp/nvidia/libnvcomp"
nvcc -O3 -std=c++17 -arch=sm_90 -I"$nv/include" "$bench/nv_gpu.cu" \
  -L"$nv/lib64" -Xlinker "-rpath=$nv/lib64" -l:libnvcomp.so.6 -o "$out/nv_gpu"
window_sha=2f7cb75b95adad00af1aff27b3d42885312f4fbe
curl -fLSs --retry 3 --max-time 60 "https://raw.githubusercontent.com/yasha1971-coder/aceapex/$window_sha/scripts/gpu_a1.cu" -o "$out/pinned-gpu-a1.cu"
[[ $(git hash-object "$out/pinned-gpu-a1.cu") == 76f78bd76ee6f8c1cb8aac163ba3b4d40c72d369 ]]
python3 "$bench/window_receipts.py" "$out/pinned-gpu-a1.cu" "$out/windows.cu"
nvcc -O3 -std=c++17 -arch=sm_90 -I"$out/aceapex-src/src" -I"$nv/include" \
  "$out/windows.cu" "$out/aceapex-src/src/aceapex_gpu_lib.cu" "$out/aceapex-src/src/aceapex_gpu_abi.cpp" \
  -L"$nv/lib64" -Xlinker "-rpath=$nv/lib64" -l:libnvcomp.so.6 -lhts -lpthread -o "$out/windows"
diet_sha=a4d70a14066d2c3e5fe1849b3723e4cd423eee7e
diet="$out/dietgpu-src"
git init -q "$diet"
git -C "$diet" fetch --no-tags --depth=1 https://github.com/facebookresearch/dietgpu.git "$diet_sha"
git -C "$diet" checkout -q --detach FETCH_HEAD
[[ $(git -C "$diet" rev-parse HEAD) == "$diet_sha" ]]
# DietGPU still uses the annotation removed from recent Thrust headers.
nvcc -O3 -std=c++17 -arch=sm_90 -D__thrust_exec_check_disable__= -I"$diet" "$bench/diet_gpu.cu" \
  "$diet/dietgpu/ans/"{GpuANSDecode,GpuANSEncode,GpuANSInfo}.cu \
  "$diet/dietgpu/utils/"{DeviceUtils,StackDeviceMemory}.cpp -lglog -lpthread -o "$out/diet_gpu"
{
  printf 'aceapex_commit=%s\n' "$codec_sha"
  printf 'nvcomp_version=%s\n' 6.0.0.12
  printf 'window_driver_commit=%s\n' "$window_sha"
  printf 'dietgpu_commit=%s\n' "$diet_sha"
  g++ --version | sed -n '1p'
  nvcc --version
  dpkg-query -W libzstd-dev libhts-dev tabix
} > "$out/build-versions.txt"

printf 'CAE GPU tiny check\n%.0s' {1..512} > "$out/fixture.bin"
python3 "$bench/cpu.py" "$out/libaceapex-bench.so" "$out/fixture.bin" "$out/unused.jsonl" --smoke
AX_PROFILE=open "$out/aceapex" c --level 12 --threads 1 --in "$out/fixture.bin" --out "$out/fixture.aet"
"$out/aceapex" d --threads 1 --in "$out/fixture.aet" --out "$out/fixture.restored"
cmp "$out/fixture.bin" "$out/fixture.restored"
