#!/usr/bin/env bash
set -euo pipefail
umask 077

here=$(cd -- "$(dirname -- "$0")" && pwd)
work=$(mktemp -d /root/kv-worker.XXXXXXXX)
results="$work/results"
build="$work/build"
data="$work/data"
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
    --wait-seconds 900 >/dev/null 2>&1 || status=1
  exit "$status"
}
trap finish EXIT
trap 'exit 143' TERM
exec >>"$results/worker.log" 2>&1

date -u +%FT%TZ > "$results/start-utc.txt"
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv > "$results/gpu.csv"
[[ $(wc -l < "$results/gpu.csv") == 2 ]]
grep -q '^NVIDIA H100 ' "$results/gpu.csv"
lscpu > "$results/cpu.txt"
uname -srmo > "$results/kernel.txt"

bash "$here/build.sh" "$build"
cp "$build/build-versions.txt" "$results/"
python3 -m venv "$work/venv"
python="$work/venv/bin/python"
"$python" -m pip install --timeout 60 --retries 2 --index-url https://download.pytorch.org/whl/cu130 'torch==2.14.1+cu130'
"$python" -m pip install --timeout 60 --retries 2 'transformers==5.24.1'
"$python" -m pip freeze > "$results/python-versions.txt"
curl -fLsS --retry 3 --connect-timeout 15 --max-time 240 https://mattmahoney.net/dc/enwik8.zip -o "$work/enwik8.zip"
unzip -p "$work/enwik8.zip" enwik8 > "$work/enwik8"
[[ $(wc -c < "$work/enwik8") == 100000000 ]]
sha256sum "$work/enwik8" | cut -d ' ' -f 1 > "$results/enwik8-source.sha256"

# Reject unusable GPU paths before downloading model weights.
python3 - "$work/fixture" <<'PY'
import pathlib, random, sys
pathlib.Path(sys.argv[1]).write_bytes(random.Random(31415).randbytes(3 * 131072))
PY
AX_PROFILE=open "$build/aceapex" c --level 12 --threads 1 --in "$work/fixture" --out "$work/fixture.aet"
python3 "$here/kv_cpu_pack.py" "$work/fixture" "$work/fixture.pack" --build "$build" > "$results/smoke-cpu.jsonl"
"$build/ace_kv" "$work/fixture" "$work/fixture.aet" "$work/fixture.pack" > "$results/smoke-aceapex.jsonl"
"$build/nv_kv" "$work/fixture" > "$results/smoke-nvcomp.jsonl"

"$python" "$here/kv_data.py" --code-source "$build/source" --enwik "$work/enwik8" --output "$data"
cp "$data/data.json" "$results/"
python3 - "$data/data.json" > "$results/reference.json" <<'PY'
import json, pathlib, sys

record = json.loads(pathlib.Path(sys.argv[1]).read_text())
reference = {
    "enwik8_4k": (117440512, "317a2051da5cf9504b5495bf91e57cf0b53262aa9c86923c3e33834368f868e8"),
    "code_16k": (469762048, "0f93caffc7a5ffd417e39026bb16fb5769990b0be38b5f26ee2e36e4a20b9a8a"),
}
observations = {}
for name, (length, digest) in reference.items():
    item = record["datasets"][name]
    if item["bytes"] != length or item["frame_bytes"] != 131072:
        raise ValueError("benchmark input geometry changes")
    observations[name] = {"reference_sha256": digest, "equal": digest == item["sha256"]}
print(json.dumps(observations))
PY

for case in enwik8_4k code_16k; do
  src="$data/$case.split"
  AX_PROFILE=open "$build/aceapex" c --level 12 --threads 8 --in "$src" --out "$work/$case.aet"
  python3 "$here/kv_cpu_pack.py" "$src" "$work/$case.pack" --build "$build" > "$results/$case.cpu.jsonl"
  "$build/ace_kv" "$src" "$work/$case.aet" "$work/$case.pack" > "$results/$case.aceapex.jsonl"
  "$build/nv_kv" "$src" > "$results/$case.nvcomp.jsonl"
done

python3 - "$data/code_16k.split" "$work/code_16k-x5.split" > "$results/code_16k-x5.sha256" <<'PY'
import hashlib, pathlib, sys
path = pathlib.Path(sys.argv[1])
total = hashlib.sha256()
with pathlib.Path(sys.argv[2]).open("xb") as out:
    for _ in range(5):
        with path.open("rb") as src:
            while block := src.read(4 * 1024 * 1024):
                total.update(block)
                out.write(block)
print(total.hexdigest())
PY
AX_PROFILE=open "$build/aceapex" c --level 12 --threads 8 --in "$work/code_16k-x5.split" --out "$work/code_16k-x5.aet"
"$build/ace_kv" "$work/code_16k-x5.split" "$work/code_16k-x5.aet" - > "$results/code_16k-x5.aceapex.jsonl"
date -u +%FT%TZ > "$results/end-utc.txt"
