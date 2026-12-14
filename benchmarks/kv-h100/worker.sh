#!/usr/bin/env bash
set -euo pipefail
umask 077

here=$(cd -- "$(dirname -- "$0")" && pwd)
public="$here/../kv-cache"

run_measurement() {
  local work=$1
  local results="$work/results" build="$work/build" data="$work/data"
  local python="$work/venv/bin/python"
  export HF_HOME="$work/hf" HF_HUB_DISABLE_IMPLICIT_TOKEN=1 HF_HUB_DISABLE_PROGRESS_BARS=1
  date -u +%FT%TZ > "$results/start-utc.txt"
  nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv > "$results/gpu.csv"
  [[ $(wc -l < "$results/gpu.csv") == 2 ]]
  grep -q '^NVIDIA H100 ' "$results/gpu.csv"
  lscpu > "$results/cpu.txt"
  uname -srmo > "$results/kernel.txt"

  bash "$here/build.sh" "$build"
  cp "$build/build-versions.txt" "$results/"
  python3 -m venv "$work/venv"
  "$python" -m pip install --timeout 60 --retries 2 --index-url https://download.pytorch.org/whl/cu130 'torch==2.14.1+cu130'
  "$python" -m pip install --timeout 60 --retries 2 'transformers==5.24.1'
  "$python" -m pip freeze > "$results/python-versions.txt"
  curl -fLsS --retry 3 --connect-timeout 15 --max-time 240 https://mattmahoney.net/dc/enwik8.zip -o "$work/enwik8.zip"
  unzip -p "$work/enwik8.zip" enwik8 > "$work/enwik8"
  [[ $(wc -c < "$work/enwik8") == 100000000 ]]
  sha256sum "$work/enwik8" | cut -d ' ' -f 1 > "$results/enwik8-source.sha256"

  python3 - "$work" <<'PY'
import pathlib, random, sys

work = pathlib.Path(sys.argv[1])
(work / 'smoke.bf16').write_bytes(random.Random(31415).randbytes(3 * 131072))
(work / 'smoke.fp8').write_bytes(random.Random(31415).randbytes(3 * 65536))
PY
  "$build/kvgpu" "$work/smoke.bf16" 131072 bf16split > "$results/smoke.bf16.log"
  "$build/kvgpu" "$work/smoke.fp8" 65536 fp8 > "$results/smoke.fp8.log"
  AX_PROFILE=open "$build/aceapex" c --level 12 --threads 1 --in "$work/smoke.bf16" --out "$work/smoke.aet"
  "$build/ace_kv" "$work/smoke.bf16" "$work/smoke.aet" - > "$results/smoke.aceapex.jsonl"

  "$python" "$public/gen.py" --aceapex-source "$build/source" --enwik8 "$work/enwik8" --output-dir "$data"
  cp "$data/data.json" "$results/"
  python3 - "$data" "$public/data.sha256" "$work" > "$results/reference.json" <<'PY'
import hashlib, json, pathlib, sys

data, checksums, work = map(pathlib.Path, sys.argv[1:])
manifest = json.loads((data / 'data.json').read_bytes())
reference = {name: digest for digest, name in map(str.split, checksums.read_text().splitlines())}
lengths = {'enwik8_4k': 117440512, 'code_16k': 469762048}
comparison = {}
for name, length in lengths.items():
    for kind, size, frame in (('bf16', length, 131072), ('fp8', length // 2, 65536)):
        filename = f'{name}.{kind}'
        entry = manifest['datasets'][name][kind]
        with (data / filename).open('rb') as source:
            digest = hashlib.file_digest(source, 'sha256').hexdigest()
        if entry['bytes'] != size or (data / filename).stat().st_size != size:
            raise ValueError(f'{filename}: input length mismatch')
        if entry['frame_bytes'] != frame or entry['sha256'] != digest:
            raise ValueError(f'{filename}: geometry or SHA-256 mismatch')
        comparison[filename] = {'reference_sha256': reference[filename], 'equal': digest == reference[filename]}

    # ACEAPEX takes the two byte planes together within each original frame.
    with (data / f'{name}.bf16').open('rb') as source, (work / f'{name}.split').open('xb') as output:
        while frame := source.read(131072):
            if len(frame) != 131072:
                raise ValueError('short BF16 frame')
            output.write(frame[1::2])
            output.write(frame[0::2])

large_digest = hashlib.sha256()
with (work / 'code_16k-x5.split').open('xb') as output:
    for repeat in range(5):
        with (work / 'code_16k.split').open('rb') as source:
            while chunk := source.read(4 * 1024 * 1024):
                output.write(chunk)
                large_digest.update(chunk)
comparison['code_16k-x5.split'] = {
    'bytes': (work / 'code_16k-x5.split').stat().st_size,
    'sha256': large_digest.hexdigest(),
    'copies_of_code_16k': 5,
}
print(json.dumps(comparison, indent=2))
PY

  # Reuse the C API measurements that produced the L4 baseline.
  local name repeat block label
  for name in enwik8_4k code_16k; do
    for repeat in 1 2; do
      "$build/kvgpu" "$data/$name.bf16" 131072 bf16split > "$results/$name.$repeat.bf16split.log"
      "$build/kvgpu" "$data/$name.fp8" 65536 fp8 > "$results/$name.$repeat.fp8.log"
    done
  done
  for name in enwik8_4k code_16k code_16k-x5; do
    block=1048576
    label="$name.1MiB"
    AX_PROFILE=open ACEAPEX_BS=$block "$build/aceapex" c --level 12 --threads 8 \
      --in "$work/$name.split" --out "$work/$label.aet"
    check_block_size "$work/$label.aet" "$block"
    "$build/ace_kv" "$work/$name.split" "$work/$label.aet" - --range-details > "$results/$label.aceapex.jsonl"
  done
  AX_PROFILE=open ACEAPEX_BS=16384 "$build/aceapex" c --level 12 --threads 8 \
    --in "$work/enwik8_4k.split" --out "$work/enwik8_4k.16KiB.aet"
  check_block_size "$work/enwik8_4k.16KiB.aet" 16384
  "$build/ace_kv" "$work/enwik8_4k.split" "$work/enwik8_4k.16KiB.aet" - --range-details \
    > "$results/enwik8_4k.16KiB.aceapex.jsonl"
  python3 "$here/judge.py" "$results" > "$results/judge.json"

  # The 7B run is optional. Preserve completed core rows if the download or model fails.
  if (( KV_MEASURE_DEADLINE - $(date +%s) >= 1800 )); then
    if timeout --kill-after=15s 1500s bash "$0" optional7b "$work"; then
      printf 'complete\n' > "$results/optional-7b.status"
    else
      printf 'optional 7B failed or timed out\n' > "$results/optional-7b.status"
    fi
  else
    printf 'omitted: fewer than 30 minutes in the measurement budget\n' > "$results/optional-7b.status"
  fi
  date -u +%FT%TZ > "$results/end-utc.txt"
}

check_block_size() {
  python3 - "$1" "$2" <<'PY'
from pathlib import Path
import sys

with Path(sys.argv[1]).open('rb') as archive:
    header = archive.read(24)
if len(header) != 24 or int.from_bytes(header[20:24], 'little') != int(sys.argv[2]):
    raise ValueError('ACEAPEX archive block size mismatch')
PY
}

run_optional7b() {
  local work=$1
  local build="$work/build" data="$work/data-7b"
  "$work/venv/bin/python" "$public/gen.py" --aceapex-source "$build/source" --enwik8 "$work/enwik8" \
    --output-dir "$data" --model Qwen/Qwen2.5-7B-Instruct --revision a09a35458c702b33eeacc393d103063234e8bc28 \
    --enwik-tokens 256 --code-tokens 16384
  cp "$data/data.json" "$work/results/optional-7b-data.json"
  local frame
  frame=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["datasets"]["code_16k"]["bf16"]["frame_bytes"])' "$data/data.json")
  "$build/kvgpu" "$data/code_16k.bf16" "$frame" bf16split > "$work/results/optional-7b.bf16split.log"
}

case ${1:-} in
  compute) run_measurement "${2:?missing work directory}"; exit ;;
  optional7b) run_optional7b "${2:?missing work directory}"; exit ;;
esac

work=$(mktemp -d /root/kv-worker.XXXXXXXX)
results="$work/results"
mkdir "$results"
printf '%s' "$KV_RECIPIENT_B64" | base64 -d > "$work/recipient.pem"
unset KV_RECIPIENT_B64

finish() {
  local status=$?
  trap - EXIT
  set +e
  printf '{"status":%d}\n' "$status" > "$results/state.json"
  python3 "$here/private_receipt.py" serve --results "$results" \
    --recipient "$work/recipient.pem" --run-id "$KV_RUN_ID" --started-at "$KV_START" \
    --wait-seconds "$KV_RECEIPT_WAIT_SECONDS" >/dev/null 2>&1 || status=1
  exit "$status"
}
trap finish EXIT
trap 'exit 143' TERM
exec >> "$results/worker.log" 2>&1

seconds=$((KV_MEASURE_DEADLINE - $(date +%s)))
(( seconds > 0 ))
timeout --kill-after=15s "${seconds}s" bash "$0" compute "$work"
