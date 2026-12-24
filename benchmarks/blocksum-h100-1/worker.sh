#!/usr/bin/env bash
# HW-BLOCKSUM-H100-1. CPU gate and one GPU worker, no provider credentials.
set -euo pipefail
export LC_ALL=C DEBIAN_FRONTEND=noninteractive PATH=/usr/local/cuda/bin:$PATH
base=$(cd "$(dirname "$0")" && pwd)
mode=$1
[[ $mode == preflight || $mode == run ]]
pin=912ee4d84a20f81b450ba16869df6c3d0ef0b730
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
apt-get -o Acquire::Retries=2 install -qqy --no-install-recommends git ca-certificates curl g++ binutils make pkg-config libzstd-dev python3 util-linux >apt.log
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
g++ --version | head -1
pkg-config --modversion libzstd
download() {
 curl -fLsS --retry 2 --connect-timeout 15 --max-time 120 -o "$2" "$1"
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
git -C ace fetch --no-tags --depth=1 https://github.com/yasha1971-coder/aceapex.git "$pin"
git -C ace checkout --detach FETCH_HEAD
test "$(git -C ace rev-parse HEAD)" = "$pin"
echo "$pin" >results/ace.commit
echo '6c5349d37d346354f84a4cd37ffa2a88c53e3655375a6ee50f5113d9f0e4f026  ace/scripts/gpu_bsum_test.cu'|sha256sum -c
make -C ace -j3 aceapex >results/cpu-build.txt 2>&1 &
cpu_pid=$!
download https://files.pythonhosted.org/packages/b7/20/e025aa3fa2ee33ee6a4871aa5a9e10b05472913adaff649ba21f2c98291d/nvidia_libnvcomp_cu12-5.3.0.16-py3-none-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl native.whl
echo '535944be2e37ead56ad1ef80e9dd58a3126fc2ccf238ddffc9d1cb7a48f5300a  native.whl'|sha256sum -c
python3 -m zipfile -e native.whl nv
nv=$work/nv/nvidia/libnvcomp
export LD_LIBRARY_PATH="$nv/lib64:${LD_LIBRARY_PATH:-}"
flags=(-O3 -std=c++17 -arch=sm_90 -Iace/src -DACEAPEX_GPU_NVCOMP -I"$nv/include" -L"$nv/lib64" -l:libnvcomp.so.5 -lzstd -Xlinker "-rpath=$nv/lib64")
set -x
nvcc -o t ace/scripts/gpu_bsum_test.cu ace/src/aceapex_gpu_lib.cu ace/src/aceapex_gpu_abi.cpp ace/src/aceapex_gpu_isolate.cpp "${flags[@]}"
nvcc -o nvz "$base/nvz.cu" "${flags[@]}"
set +x
wait "$cpu_pid" || { tail -12 results/cpu-build.txt;exit 1; }
wait "$data_pid"
sha256sum -c results/input.sha256
sha256sum ace/aceapex t nvz ace/scripts/gpu_bsum_test.cu "$nv/lib64/libnvcomp.so.5" >results/binaries.sha256
names=(chr1.ra-gpu chr1.ra silesia.ra-gpu silesia.ra)
for name in "${names[@]}";do
  src=chr1.fa; if [[ $name == silesia.* ]];then src=silesia.tar;fi
  set -x
  ace/aceapex c --level 12 --threads 8 "--${name#*.}" --in "$src" --out "$name.aet"
  ace/aceapex d --threads 1 --in "$name.aet" --out out
  cmp "$src" out
  set +x
  echo "CPU_EXACT $name $(stat -c%s "$name.aet")"
  sha256sum "$name.aet" >>results/archives.sha256
done
python3 -B "$base/freecheck.py" | tee results/freecheck.log
grep -Fqx 'FREE_HOST_CONTROLS_PASS (no GPU execution)' results/freecheck.log
if [[ $mode == preflight ]];then
  for src in chr1.fa silesia.tar;do ./nvz "$src" "$src.frames" preflight; done
  sha256sum -c results/archives.sha256
  sha256sum -c results/input.sha256
  echo BLOCKSUM_FREE_PASS
  exit 0
fi
# Four fixed archives, one execution per archive. Never resample a slow point.
for name in "${names[@]}";do
  src=chr1.fa; if [[ $name == silesia.* ]];then src=silesia.tar;fi
  echo "GPU_CASE ./t $name.aet $src 31 $(date -u +%FT%TZ)"
  rc=0
  timeout -k 3s 100s ./t "$name.aet" "$src" 31 > "results/$name.log" 2>&1 || rc=$?
  echo "$rc" > "results/$name.rc"
  python3 -B "$base/validate.py" "$name" "results/$name.log" >"results/$name.json"
  [[ $rc == 0 ]]
done
sha256sum -c results/archives.sha256
sha256sum -c results/input.sha256
echo BLOCKSUM_CASES_PASS
if (( SECONDS < 960 )); then
  for src in chr1.fa silesia.tar;do
    timeout -k 3s 45s ./nvz "$src" "$src.frames" run > "results/nvz.$src.log" 2>&1
    grep -q '^NV_EXACT 31/31 ' "results/nvz.$src.log"
    sha256sum "$src.frames" >>results/nvz.sha256
  done
else
  echo NVCOMP_SKIPPED_TIME
fi
nvidia-smi --query-gpu=name,clocks.sm,memory.total --format=csv >results/end.csv || true
echo BLOCKSUM_WORKER_PASS
