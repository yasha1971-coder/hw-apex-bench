#!/usr/bin/env bash
set -euo pipefail

bench=$(cd -- "$(dirname -- "$0")" && pwd)
codec_sha=$1
bench_sha=$2
[[ $codec_sha == e2cb0463c30d6d3dcce7321cc0ac80f779a09b30 && $bench_sha =~ ^[a-f0-9]{40}$ ]]
work=$(mktemp -d /root/trunk-gpu.XXXXXXXX)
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
receipt_root="$volume_dir/hw-trunk-gpu-1"
[[ ! -L $receipt_root ]]
mkdir -p -- "$receipt_root"
candidate="$receipt_root/$GPU_BENCH_VOLUME_RUN"
mkdir -- "$candidate"
volume_receipt=$candidate

date -u +%FT%TZ > "$results/start-utc.txt"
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
"$build/trunk_ace_gpu" "$build/fixture.aet" "$build/fixture.bin" > "$results/smoke-aceapex.jsonl"
"$build/trunk_nv_gpu" "$build/fixture.bin" > "$results/smoke-nvcomp.jsonl"

for corpus in chr1.fa clean.fastq; do
  input="$raw/$corpus"
  archive="$work/$corpus.aet"
  restored="$work/$corpus.restored"
  env -u AX_PROFILE "$build/aceapex" c --level 12 --threads 1 --in "$input" --out "$archive"
  "$build/aceapex" d --threads 1 --in "$archive" --out "$restored"
  cmp "$input" "$restored"
  (
    cd "$raw"
    sha256sum "$corpus"
    wc -c "$corpus"
  ) > "$results/$corpus-input.txt"
  (
    cd "$work"
    sha256sum "$corpus.aet" "$corpus.restored"
    wc -c "$corpus.aet"
    wc -c "$corpus.restored"
  ) > "$results/$corpus-archive.txt"
  if [[ $corpus == chr1.fa ]]; then
    expected_archive=857c0a122392563294881aed06a497bcec46970fe1dfaf141a8f8252743e6406
  else
    expected_archive=7f2016639479fef9d7d831dc600de49f70d6af920a1a3f4736cd0cae4a8d9d85
  fi
  printf '%s  %s\n' "$expected_archive" "$archive" | sha256sum -c -
done

# Both input files and independently recreated CPU archives must pass the identity gate
# before timing either corpus on the GPU.
for corpus in chr1.fa clean.fastq; do
  input="$raw/$corpus"
  archive="$work/$corpus.aet"
  "$build/trunk_ace_gpu" "$archive" "$input" > "$results/$corpus-ace.jsonl"
  "$build/trunk_nv_gpu" "$input" > "$results/$corpus-nvcomp.jsonl"
done
if ! nvidia-smi --query-gpu=name,driver_version,clocks.current.sm,clocks.current.memory,memory.total,power.limit --format=csv > "$results/gpu-end.csv"; then
  printf 'Optional post-measurement GPU telemetry failed.\n' >&2
fi
date -u +%FT%TZ > "$results/end-utc.txt"
