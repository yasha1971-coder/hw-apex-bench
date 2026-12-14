#!/usr/bin/env bash
set -euo pipefail

here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
usage() {
  cat <<'EOF'
Usage:
  bash run.sh method-check --work-dir DIR
  bash run.sh reproduce --enwik8 FILE --work-dir DIR

Use a Python environment with NumPy and zstandard for method-check.
For reproduce, also install PyTorch and Transformers, and point NVCOMP_ROOT
at a CUDA 13 nvCOMP 6.1.0.15 installation with include/ and lib64/ (or lib/).
JOBS controls build parallelism (default: 2).
EOF
}

mode=${1:---help}
case "$mode" in
  --help|-h) usage; exit 0 ;;
  method-check|reproduce) shift ;;
  *) usage >&2; exit 2 ;;
esac
work=
enwik8=
while (( $# )); do
  case "$1" in
    --work-dir) work=${2:?missing --work-dir value}; shift 2 ;;
    --enwik8) enwik8=${2:?missing --enwik8 value}; shift 2 ;;
    *) usage >&2; exit 2 ;;
  esac
done
if [[ -z $work || ( $mode == reproduce && ! -f $enwik8 ) ]]; then
  usage >&2
  exit 2
fi
mkdir -p -- "$work"
work=$(cd -- "$work" && pwd)
python=${PYTHON:-python3}

method_check() {
  local corpus="$work/kv_payloads.npz"
  local url=https://raw.githubusercontent.com/mynotwo/kvbytepack/d4039cdcaed434ba2f63dd4bc2eed2c6265b79fa/results/aibrix_layout/model_capture/kv_payloads.npz
  if [[ ! -f $corpus ]]; then
    curl -fLsS --retry 3 --connect-timeout 15 --max-time 120 --output "$corpus.download" "$url"
    mv -- "$corpus.download" "$corpus"
  fi
  printf '%s  %s\n' 8596ac9a5b7475ee61b26c72847966ec846cb02ccee934868725db298143c211 "$corpus" | sha256sum -c -
  "$python" "$here/kbp3.py" "$corpus"
}

method_check
[[ $mode == reproduce ]] || exit 0

fetch_commit() {
  local dir=$1 remote=$2 commit=$3
  if [[ ! -d $dir/.git ]]; then
    git init -q "$dir"
    git -C "$dir" fetch -q --depth 1 "$remote" "$commit"
    git -C "$dir" checkout -q --detach FETCH_HEAD
  fi
  if [[ $(git -C "$dir" rev-parse HEAD) != "$commit" || -n $(git -C "$dir" status --porcelain) ]]; then
    printf 'Expected a clean checkout of %s at %s\n' "$commit" "$dir" >&2
    return 1
  fi
}

jobs=${JOBS:-2}
nvcomp=${NVCOMP_ROOT:?set NVCOMP_ROOT to the installed nvCOMP 6.1.0.15 directory}
nvcomp=$(cd -- "$nvcomp" && pwd)
nvlib="$nvcomp/lib64"
[[ -d $nvlib ]] || nvlib="$nvcomp/lib"
[[ -f $nvcomp/include/nvcomp/zstd.h && -e $nvlib/libnvcomp.so.6 ]] || {
  printf 'nvCOMP include/ and lib64/ (or lib/) required\n' >&2
  exit 1
}
ax="$work/aceapex"
zs="$work/zstd"
diet="$work/dietgpu"
prefix="$work/prefix"
bin="$work/bin"
data="$work/data"
mkdir -p -- "$bin" "$data"
fetch_commit "$ax" https://github.com/yasha1971-coder/aceapex.git 81c68627b74cc93283bafff11aee49c635f5bb01
fetch_commit "$zs" https://github.com/meta/zstd.git 916e8e70b33317d469a41ee837e47317807815c8
fetch_commit "$diet" https://github.com/facebookresearch/dietgpu.git a4d70a14066d2c3e5fe1849b3723e4cd423eee7e
git -C "$diet" submodule update --init --recursive

cmake -S "$zs/build/cmake" -B "$work/build-zstd" \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_LIBDIR=lib \
  -DZSTD_BUILD_SHARED=OFF -DZSTD_BUILD_STATIC=ON -DZSTD_BUILD_PROGRAMS=OFF
cmake --build "$work/build-zstd" --parallel "$jobs"
cmake --install "$work/build-zstd" --prefix "$prefix"
cmake -S "$ax" -B "$work/build-aceapex" \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH="$prefix" \
  -DBUILD_SHARED_LIBS=OFF -DACEAPEX_BUILD_CLI=OFF
cmake --build "$work/build-aceapex" --parallel "$jobs"
diet_prefix=$("$python" -c 'import torch; print(torch.utils.cmake_prefix_path)')
cmake -S "$diet" -B "$work/build-dietgpu" \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH="$diet_prefix"
cmake --build "$work/build-dietgpu" --target gpu_ans --parallel "$jobs"

axlib="$work/build-aceapex/libaceapex.a"
zlib="$prefix/lib/libzstd.a"
dietlib="$work/build-dietgpu/lib"
"${CXX:-c++}" -std=c++17 -O3 -I"$ax/src" -I"$prefix/include" \
  "$here/kvcpu.cpp" "$axlib" "$zlib" -pthread -o "$bin/kvcpu"
nvcc -std=c++17 -O3 -arch=native -DKV_ACE -DAX_NO_BWT -DACEAPEX_ENV_TUNING \
  -I"$ax/src" -I"$prefix/include" -I"$diet" -I"$nvcomp/include" \
  "$here/kvgpu.cu" "$ax/src/aceapex_gpu_lib.cu" "$ax/src/aceapex_gpu_abi.cpp" \
  "$ax/src/aceapex_api.cpp" "$zlib" -L"$dietlib" -lgpu_ans -ldietgpu_utils \
  -L"$nvlib" -l:libnvcomp.so.6 -lpthread -o "$bin/kvgpu"
export LD_LIBRARY_PATH="$dietlib:$nvlib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"

"$python" "$here/gen.py" --enwik8 "$enwik8" --aceapex-source "$ax" --output-dir "$data" \
  --revision 989aa7980e4cf806f80c7fef2b1adb7bc71aa306
(
  cd -- "$data"
  grep -E '  (enwik8_4k|code_16k)\.(bf16|fp8)$' "$here/data.sha256" | sha256sum -c -
)

cpu_codecs=()
for level in {1..19}; do cpu_codecs+=("zstd-$level"); done
for name in enwik8_4k code_16k; do
  for repeat in 1 2; do
    "$bin/kvcpu" "$data/$name.bf16" 131072 "${cpu_codecs[@]}" aceapex-13 |
      tee "$work/$name.$repeat.cpu.log"
    AX_PROFILE=open ACEAPEX_BS=1048576 "$bin/kvgpu" "$data/$name.bf16" 131072 bf16split ace |
      tee "$work/$name.bf16split.$repeat.gpu.log"
    "$bin/kvgpu" "$data/$name.bf16" 131072 bf16plain |
      tee "$work/$name.bf16plain.$repeat.gpu.log"
    "$bin/kvgpu" "$data/$name.fp8" 65536 fp8 |
      tee "$work/$name.fp8.$repeat.gpu.log"
  done
done
