#!/usr/bin/env bash
set -euo pipefail

here=$(cd -- "$(dirname -- "$0")" && pwd)
out=$1
mkdir -p "$out"
out=$(cd -- "$out" && pwd)
export PATH=/usr/local/cuda/bin:$PATH
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq ca-certificates curl g++ git libzstd-dev make openssl python3 python3-venv unzip

source="$out/source"
codec=81c68627b74cc93283bafff11aee49c635f5bb01
git init -q "$source"
git -C "$source" fetch -q --depth=1 https://github.com/yasha1971-coder/aceapex.git "$codec"
git -C "$source" checkout -q --detach FETCH_HEAD
[[ $(git -C "$source" rev-parse HEAD) == "$codec" ]]
make -C "$source" -j4 aceapex
cp "$source/aceapex" "$out/aceapex"
g++ -std=c++17 -O3 -march=native -shared -fPIC -I"$source/src" \
  -I"$source/third_party/libsais/include" "$source/src/aceapex_api.cpp" -lzstd -pthread -o "$out/libaceapex.so"
nvcc -O3 -std=c++17 -arch=sm_90 -I"$source/src" -I"$here/../gpu-vram" \
  "$here/ace_kv.cu" "$source/src/aceapex_gpu_lib.cu" "$source/src/aceapex_gpu_abi.cpp" -o "$out/ace_kv"

wheel="$out/nvcomp-native.whl"
url=https://files.pythonhosted.org/packages/19/55/07b88c347424edba46361691937948e10b2fd9b4a12b6ecfa0a262cf0d8d/nvidia_libnvcomp_cu12-6.0.0.12-py3-none-manylinux_2_24_x86_64.manylinux_2_28_x86_64.whl
curl -fLsS --retry 3 --connect-timeout 15 --max-time 240 "$url" -o "$wheel"
printf '%s  %s\n' 9b8210d6ae6ee87ec74ea2fb2868c403c441bac4f3a5c60907e8bc0293297bd1 "$wheel" | sha256sum -c -
python3 -m zipfile -e "$wheel" "$out/nvcomp"
nv="$out/nvcomp/nvidia/libnvcomp"
nvcc -O3 -std=c++17 -arch=sm_90 -I"$nv/include" "$here/nv_kv.cu" \
  -L"$nv/lib64" -Xlinker "-rpath=$nv/lib64" -l:libnvcomp.so.6 -o "$out/nv_kv"
{
  printf 'aceapex=%s\nnvcomp=%s\n' "$codec" 6.0.0.12
  g++ --version | sed -n '1p'
  nvcc --version
  dpkg-query -W libzstd-dev
} > "$out/build-versions.txt"

printf 'KV smoke test\n%.0s' {1..2048} > "$out/fixture.bin"
AX_PROFILE=open "$out/aceapex" c --level 12 --threads 1 --in "$out/fixture.bin" --out "$out/fixture.aet"
"$out/aceapex" d --threads 1 --in "$out/fixture.aet" --out "$out/fixture.restored"
cmp "$out/fixture.bin" "$out/fixture.restored"
python3 - "$out/fixture.frames" <<'PY'
import pathlib, random, sys
pathlib.Path(sys.argv[1]).write_bytes(random.Random(31415).randbytes(3 * 131072))
PY
python3 "$here/kv_cpu_pack.py" "$out/fixture.frames" "$out/fixture.pack" --build "$out" > "$out/fixture.cpu.jsonl"
python3 - "$here" "$out" <<'PY'
import hashlib
import pathlib
import sys

sys.path.insert(0, sys.argv[1])
from kv_data import save_frames

root = pathlib.Path(sys.argv[2])
frames = [b"aAbB", b"cCdD", b"eEfF"]
record = save_frames(iter(frames), 4, root, "split-smoke")
assert record["frames"] == 3 and record["sha256"] == hashlib.sha256(b"".join(frames)).hexdigest()
assert (root / "split-smoke.kv").read_bytes() == b"aAbBcCdDeEfF"
assert (root / "split-smoke.split").read_bytes() == b"ABabCDcdEFef"
PY
