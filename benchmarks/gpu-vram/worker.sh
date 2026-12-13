#!/usr/bin/env bash
set -euo pipefail

bench=$(cd -- "$(dirname -- "$0")" && pwd)
codec_sha=$1
bench_sha=$2
[[ $codec_sha =~ ^[a-f0-9]{40}$ && $bench_sha =~ ^[a-f0-9]{40}$ ]]
work=$(mktemp -d /root/gpu-vram.XXXXXXXX)
raw="$work/input"
results="$work/results"
build="$work/build"
mkdir "$raw" "$results"

finish() {
  local status=$?
  trap - EXIT
  set +e
  printf '{"status":%d,"benchmark_sha":"%s","codec_sha":"%s"}\n' "$status" "$bench_sha" "$codec_sha" > "$results/state.json"
  tar -czf "$work/receipt.tar.gz" -C "$work" results
  if [[ $? == 0 && -n ${GPU_BENCH_RECEIPT_KEY:-} && -x $(command -v python3) ]]; then
    python3 "$bench/serve_receipt.py" "$work/receipt.tar.gz" || status=1
  fi
  exit "$status"
}
trap finish EXIT
trap 'exit 143' TERM
exec > >(tee -a "$results/worker.log") 2>&1

date -u +%FT%TZ > "$results/start-utc.txt"
nvidia-smi --query-gpu=name,driver_version,clocks.max.sm,clocks.max.mem,memory.total,power.limit --format=csv > "$results/gpu.csv"
[[ $(wc -l < "$results/gpu.csv") == 2 ]]
grep -q '^NVIDIA H100 ' "$results/gpu.csv"
lscpu > "$results/cpu.txt"
uname -srmo > "$results/kernel.txt"
awk '/Cpus_allowed_list/ {print}' /proc/self/status >> "$results/cpu.txt"
if [[ -r /sys/fs/cgroup/cpu.max ]]; then cat /sys/fs/cgroup/cpu.max >> "$results/cpu.txt"; fi

bash "$bench/build.sh" "$codec_sha" "$build"
cp "$build/build-versions.txt" "$results/"
gpu="$build/ace_gpu"
ace="$build/aceapex"
"$gpu" "$build/fixture.aet" "$build/fixture.bin" > "$results/smoke-aceapex.jsonl"
"$build/nv_gpu" "$build/fixture.bin" > "$results/smoke-nvcomp.jsonl"

checksum() { printf '%s  %s\n' "$1" "$2" | sha256sum -c -; }
fetch_gzip() {
  local target=$1 sha=$2 url
  shift 2
  for url in "$@"; do
    if curl --fail --location --silent --show-error --retry 2 --connect-timeout 15 --max-time 280 \
      "$url" -o "$target.gz" && gzip -dc "$target.gz" > "$target" && checksum "$sha" "$target"; then
      return
    fi
  done
  return 1
}

fetch_gzip "$raw/chr1.fa" 04ee6db2e94ccc4daddc168453189d8c17a01454ba67ac0443a73a0401408ee0 \
  https://hgdownload.soe.ucsc.edu/goldenPath/hg38/chromosomes/chr1.fa.gz \
  https://hgdownload.gi.ucsc.edu/goldenPath/hg38/chromosomes/chr1.fa.gz
fetch_gzip "$raw/silesia.ref.tar" a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2 \
  https://github.com/DataCompression/corpus-collection/raw/main/Silesia-Corpus/silesia.tar.gz
(
  cd "$raw"
  sha256sum chr1.fa silesia.ref.tar
  wc -c chr1.fa silesia.ref.tar
) > "$results/input-digests.txt"

AX_PROFILE=open "$ace" c --level 12 --threads 16 --in "$raw/chr1.fa" --out "$work/chr1.aet"
"$ace" d --threads 16 --in "$work/chr1.aet" --out "$work/chr1.cpu.fa"
cmp "$raw/chr1.fa" "$work/chr1.cpu.fa"
(
  cd "$work"
  sha256sum chr1.aet chr1.cpu.fa
  wc -c chr1.aet chr1.cpu.fa
) > "$results/g1-cpu.txt"
"$gpu" "$work/chr1.aet" "$raw/chr1.fa" > "$results/chr1-aceapex.jsonl"
"$build/nv_gpu" "$raw/chr1.fa" > "$results/chr1-nvcomp.jsonl"
"$build/diet_gpu" "$raw/chr1.fa" > "$results/chr1-dietgpu.jsonl"
"$build/windows" "$work/chr1.aet" "$raw/chr1.fa" - 10000 16384 50 16 > "$results/chr1-windows.txt"
python3 "$bench/cpu.py" "$build/libaceapex-bench.so" "$raw/silesia.ref.tar" "$results/cpu-abba.jsonl"

bash "$bench/prepare_cold.sh" "$raw/cold"
for corpus in hprc-prefixes.fa git-snapshots.tar-concat nasa-http-jul95.log; do
  input="$raw/cold/$corpus"
  archive="$work/$corpus.aet"
  long="$work/$corpus.zst"
  (
    cd "$raw/cold"
    sha256sum "$corpus"
    wc -c "$corpus"
  ) > "$results/$corpus.input.txt"
  AX_PROFILE=open "$ace" c --level 12 --threads 16 --in "$input" --out "$archive"
  zstd -q -T1 -3 --long=31 "$input" -o "$long"
  "$build/ace_cold" "$input" "$archive" "$long" > "$results/$corpus.disk.jsonl"
  "$build/nv_gpu" "$input" "$work/$corpus.nvcomp" >> "$results/$corpus.disk.jsonl"
done
date -u +%FT%TZ > "$results/end-utc.txt"
