#!/usr/bin/env bash
# HW-XXHGPU-H100-1. Only real cases on the single rental. No stored volume.
set -euo pipefail
export LC_ALL=C DEBIAN_FRONTEND=noninteractive PATH=/usr/local/cuda/bin:$PATH
base=$(cd "$(dirname "$0")" && pwd)
mode=$1
[[ $mode == preflight || $mode == run ]]
pin=aa8129d41609d1be4b6037124aa957f68e48554f
work=$(mktemp -d)
cd "$work"
mkdir results
finish() {
  local status=$?
  trap - EXIT
  set +e
  exec 1>&3 2>&4
  wait "$logger"
  date -u +%FT%TZ > results/end.txt
  printf '%s\n' "$status" > results/rc
  if [[ $mode == run ]]; then
    tar czf receipt.gz results || exit 1
    python3 "$base/../gpu-vram/serve_receipt.py" receipt.gz || exit 1
  fi
  exit "$status"
}
exec 3>&1 4>&2
exec > >(tee -a results/build.log) 2>&1
logger=$!
trap finish EXIT
trap 'exit 143' TERM
date -u +%FT%TZ > results/start.txt
apt-get -o Acquire::Retries=2 update -qq
apt-get -o Acquire::Retries=2 install -qqy --no-install-recommends git ca-certificates curl g++ make pkg-config libzstd-dev python3 util-linux >apt.log
if [[ $mode == run ]];then
  nvidia-smi --query-gpu=name,driver_version,clocks.max.sm,memory.total,power.limit --format=csv > results/gpu.csv
  [[ $(wc -l <results/gpu.csv) == 2 ]]
  grep -q '^NVIDIA H100 ' results/gpu.csv
  nvidia-smi --query-compute-apps=process_name --format=csv,noheader > results/processes.txt
  [[ ! -s results/processes.txt ]]
fi
lscpu |grep -E 'Model name|^CPU\(s\)|Thread\(s\)' > results/cpu.txt
uname -srmo >>results/cpu.txt
nvcc --version
g++ --version |head -1
pkg-config --modversion libzstd
download() {
 curl -fLsS --retry 3 --connect-timeout 15 --max-time 150 -o "$2" "$1"
}
get_inputs(){
 download https://hgdownload.soe.ucsc.edu/goldenPath/hg38/chromosomes/chr1.fa.gz chr1.gz || download https://hgdownload.cse.ucsc.edu/goldenPath/hg38/chromosomes/chr1.fa.gz chr1.gz || return 1
 gzip -dc chr1.gz >chr1.fa
 download https://raw.githubusercontent.com/DataCompression/corpus-collection/0aa6db9f65ba775bbd04a980a371db48dcb291da/Silesia-Corpus/silesia.tar.gz sil.gz
 gzip -dc sil.gz >silesia.tar
 echo '04ee6db2e94ccc4daddc168453189d8c17a01454ba67ac0443a73a0401408ee0  chr1.fa
a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2  silesia.tar' >results/input.sha256
 sha256sum -c results/input.sha256
 wc -c chr1.fa silesia.tar
}
get_inputs &
data_pid=$!
git init -q ace
git -C ace fetch --no-tags --depth=1 https://github.com/yasha1971-coder/aceapex.git "$pin" || git -C ace fetch --no-tags --depth=1 https://github.com/yasha1971-coder/aceapex.git xxhgpu-proto
git -C ace checkout --detach FETCH_HEAD
test "$(git -C ace rev-parse HEAD)" = "$pin"
echo "$pin" >results/ace.commit
echo 'b885e5a5d576f629a104dff7d0a8e0338adf9e52480ba143b1fce6488f94287c  ace/research/xxhgpu/xxhgpu.cu'|sha256sum -c
make -C ace -j3 aceapex >results/cpu-build.txt 2>&1 &
cpu_pid=$!
download https://files.pythonhosted.org/packages/b7/20/e025aa3fa2ee33ee6a4871aa5a9e10b05472913adaff649ba21f2c98291d/nvidia_libnvcomp_cu12-5.3.0.16-py3-none-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl native.whl
echo '535944be2e37ead56ad1ef80e9dd58a3126fc2ccf238ddffc9d1cb7a48f5300a  native.whl'|sha256sum -c
python3 -m zipfile -e native.whl nv
nv=$work/nv/nvidia/libnvcomp
export LD_LIBRARY_PATH="$nv/lib64:${LD_LIBRARY_PATH:-}"
nvcc -O3 -std=c++17 -arch=sm_90 -Iace/src -o xxhgpu ace/research/xxhgpu/xxhgpu.cu ace/src/aceapex_gpu_lib.cu ace/src/aceapex_gpu_abi.cpp ace/src/aceapex_gpu_isolate.cpp -DACEAPEX_GPU_NVCOMP -I"$nv/include" -L"$nv/lib64" -l:libnvcomp.so.5 -lzstd -Xlinker "-rpath=$nv/lib64"
wait "$cpu_pid" || { tail -12 results/cpu-build.txt;exit 1; }
wait "$data_pid"
sha256sum -c results/input.sha256
sha256sum ace/aceapex xxhgpu ace/research/xxhgpu/xxhgpu.cu "$nv/lib64/libnvcomp.so.5" >results/binaries.sha256
names=(chr1_ragpu chr1_def sil_ragpu sil_def)
for name in "${names[@]}";do
  src=chr1.fa; if [[ $name == sil_* ]];then src=silesia.tar;fi
  flags=(); if [[ $name == *_ragpu ]];then flags=(--ra-gpu);fi
  ace/aceapex c --level 12 --threads 8 "${flags[@]}" --in "$src" --out "$name.aet"
  ace/aceapex d --threads 1 --in "$name.aet" --out "$name.out"
  cmp "$name.out" "$src"
  printf 'CPU_EXACT %s\n' "$name"
  sha256sum "$name.aet" "$name.out" >>results/archives.sha256
done
if [[ $mode == preflight ]];then echo BUILD_AND_CPU_PASS; exit 0;fi
for round in 0 1 2 3 4; do
  for half in 0 1;do
    for pos in 0 1 2 3;do
      i=$(( (round+half)%2 ? 3-pos : pos ))
      name=${names[$i]}; src=chr1.fa
      if [[ $name == sil_* ]];then src=silesia.tar;fi
      file="results/$name.$round.$half.log"
      echo "PAIR $round $half $name $(date -u +%FT%TZ)"
      timeout -k 3s 65s ./xxhgpu "$name.aet" "$src" 15 >"$file" 2>&1
      python3 "$base/receipt.py" "$name.aet" <"$file"
    done
  done
done
sha256sum -c results/archives.sha256
sha256sum -c results/input.sha256
nvidia-smi --query-gpu=name,clocks.sm,memory.total --format=csv >results/end.csv || true
echo ALL_PAIRS_PASS
