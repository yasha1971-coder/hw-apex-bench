#!/usr/bin/env bash
set -euo pipefail

bench=$(cd -- "$(dirname -- "$0")" && pwd)
codec_sha=$1
bench_sha=$2
[[ $codec_sha == 90f1879e90b5d2d46bc6076fc5f1bd6037d92878 && $bench_sha =~ ^[a-f0-9]{40}$ ]]
work=$(mktemp -d /root/trunk-gpu-3.XXXXXXXX)
raw="$work/input"
results="$work/results"
build="$work/build"
volume_dir=/workspace
volume_receipt=
mkdir "$raw" "$results"

finish() {
  local status=$?
  trap - EXIT
  set +e
  exec 1>&3 2>&4
  wait "$log_pid" || status=1
  printf '{"status":%d,"benchmark_sha":"%s","codec_sha":"%s"}\n' "$status" "$bench_sha" "$codec_sha" > "$results/state.json"
  tar -czf "$work/receipt.tar.gz" -C "$work" results || exit 1
  if [[ -n $volume_receipt ]]; then
    if cp -- "$work/receipt.tar.gz" "$volume_receipt/receipt.tar.gz.incomplete" &&
      cmp -- "$work/receipt.tar.gz" "$volume_receipt/receipt.tar.gz.incomplete"; then
      mv -- "$volume_receipt/receipt.tar.gz.incomplete" "$volume_receipt/receipt.tar.gz" ||
        printf 'Could not finalize the volume receipt.\n' >&2
    else
      printf 'Could not verify the volume receipt.\n' >&2
    fi
  fi
  if [[ -n ${GPU_BENCH_RECEIPT_KEY:-} && -x $(command -v python3) ]]; then
    python3 "$bench/../gpu-vram/serve_receipt.py" "$work/receipt.tar.gz" || status=1
  fi
  exit "$status"
}
exec 3>&1 4>&2
exec > >(tee -a "$results/worker.log") 2>&1
log_pid=$!
trap finish EXIT
trap 'exit 143' TERM

[[ ${GPU_BENCH_VOLUME_RUN:-} =~ ^hw-gpu-vram-[0-9]+-[0-9]+-[a-f0-9]{10}$ ]]
[[ ! -L $volume_dir ]]
awk '$5 == "/workspace" { mounted = 1 } END { exit !mounted }' /proc/self/mountinfo
receipt_root="$volume_dir/hw-trunk-gpu-3"
[[ ! -L $receipt_root ]]
mkdir -p -- "$receipt_root"
candidate="$receipt_root/$GPU_BENCH_VOLUME_RUN"
mkdir -- "$candidate"
volume_receipt=$candidate

date -u +%FT%TZ > "$results/start-utc.txt"
(
  cd "$bench"
  sha256sum arch3_gpu.cu trunk_gpu_common.cuh trunk_nv_gpu.cu build_gpu.sh encode_archives.sh validate_archives.py worker.sh
) > "$results/harness-sha256.txt"
nvidia-smi --query-gpu=name,driver_version,clocks.max.sm,clocks.max.mem,memory.total,power.limit --format=csv > "$results/gpu.csv"
[[ $(wc -l < "$results/gpu.csv") == 2 ]]
grep -q '^NVIDIA H100 ' "$results/gpu.csv"
lscpu > "$results/cpu.txt"
uname -srmo > "$results/kernel.txt"
awk '/Cpus_allowed_list/ {print}' /proc/self/status >> "$results/cpu.txt"
if [[ -r /sys/fs/cgroup/cpu.max ]]; then cat /sys/fs/cgroup/cpu.max >> "$results/cpu.txt"; fi

cp -- "$volume_dir/data/chr1.fa" "$raw/chr1.fa"
cp -- "$volume_dir/genome/clean.fastq" "$raw/clean.fastq"
(
  cd "$raw"
  printf '%s  %s\n' 04ee6db2e94ccc4daddc168453189d8c17a01454ba67ac0443a73a0401408ee0 chr1.fa \
    4904f5398e602a1e7fb0f9490897f7dc2bbf36d4faf045e33dd8d0770284cf60 clean.fastq | sha256sum -c -
  sha256sum chr1.fa clean.fastq
  wc -c chr1.fa clean.fastq
) > "$results/volume-input-digests.txt"

bash "$bench/build_gpu.sh" "$codec_sha" "$build"
cp "$build/build-versions.txt" "$results/"
export LD_LIBRARY_PATH="$build/nvcomp/nvidia/libnvcomp/lib64:$build/aceapex-src${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
# Tiny all-profile GPU smoke gate; do not mix the tiny fixture with corpus observations.
profiles=(zstd_1m zstd_64k zstd_16k open_1m open_64k open_16k)
for profile in "${profiles[@]}"; do
  timeout --kill-after=10s 300s "$build/arch3_gpu" "$build/smoke/chr1.$profile.aet" "$build/fixture.bin" --smoke > "$results/smoke-$profile-ace.txt"
  grep -Fxq GPU_SMOKE_PASS "$results/smoke-$profile-ace.txt"
done
timeout --kill-after=10s 300s "$build/trunk_nv_gpu" "$build/fixture.bin" > "$results/smoke-nvcomp.jsonl"
mkdir "$work/archives"
bash "$bench/encode_archives.sh" "$build/aceapex" "$raw/chr1.fa" "$work/archives/chr1"
bash "$bench/encode_archives.sh" "$build/aceapex" "$raw/clean.fastq" "$work/archives/fastq"
validation=(python3 "$bench/validate_archives.py" --ace "$build/aceapex" --chr1 "$raw/chr1.fa" --fastq "$raw/clean.fastq" --archives "$work/archives" --output "$results/cpu-validation.jsonl")
"${validation[@]}"

# All twelve CPU-validated, exact v2 archives are ready. Each GPU process uses
# that file unmodified; no encode or allocation inside timed calls.
for corpus in chr1.fa clean.fastq; do
  name=chr1
  if [[ $corpus == clean.fastq ]]; then name=fastq; fi
  input="$raw/$corpus"
  for profile in "${profiles[@]}"; do
    archive="$work/archives/$name.$profile.aet"
    printf 'TIMING %s %s\n' "$corpus" "$profile"
    timeout --kill-after=10s 1200s "$build/arch3_gpu" "$archive" "$input" > "$results/$corpus-$profile-ace.jsonl"
    timeout --kill-after=10s 1200s "$build/arch3_gpu" "$archive" "$input" --corruption > "$results/$corpus-$profile-corruption.jsonl"
  done
  timeout --kill-after=10s 1200s "$build/trunk_nv_gpu" "$input" > "$results/$corpus-nvcomp.jsonl"
done
"${validation[@]}" --verify-only > "$results/archive-recheck.txt"
if ! nvidia-smi --query-gpu=name,driver_version,clocks.current.sm,clocks.current.memory,memory.total,power.limit --format=csv > "$results/gpu-end.csv"; then
  printf 'Optional post-measurement GPU telemetry failed.\n' >&2
fi
date -u +%FT%TZ > "$results/end-utc.txt"
