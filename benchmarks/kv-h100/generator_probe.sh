#!/usr/bin/env bash
set -euo pipefail
umask 077

generator=$1
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
python3 -m venv "$scratch/venv"
python="$scratch/venv/bin/python"
"$python" -m pip install --timeout 60 --retries 2 \
  --index-url https://download.pytorch.org/whl/cpu 'torch==2.14.1+cpu'
"$python" -m pip install --timeout 60 --retries 2 'transformers==5.24.1'

# The complete generator reads both prompt types. These short fixtures only
# exercise the writer. The H100 measurement supplies the original corpora.
mkdir -p "$scratch/source/src"
printf 'A short prose fixture for testing the complete key and value cache writer.\n%.0s' {1..128} >"$scratch/prose"
printf 'int square(int value) { return value * value; }\n%.0s' {1..128} >"$scratch/source/src/prompt.cpp"
model=Qwen/Qwen2.5-0.5B-Instruct
revision=2b01de6d1108f9b2b5e46a726aa678a359b6c03b
HF_HOME="$scratch/hf" HF_HUB_DISABLE_IMPLICIT_TOKEN=1 HF_HUB_DISABLE_PROGRESS_BARS=1 \
  OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 \
  "$python" "$generator" --model "$model" --revision "$revision" --device cpu \
  --enwik8 "$scratch/prose" --aceapex-source "$scratch/source" \
  --enwik-tokens 512 --code-tokens 512 --output-dir "$scratch/data"

"$python" - "$scratch/data" "$model" "$revision" <<'PY'
import hashlib
import json
import math
from pathlib import Path
import sys


def require(condition, what):
    if not condition:
        raise ValueError(f"invalid generator output: {what}")


output, model, revision = sys.argv[1:]
output = Path(output)
manifest = json.loads((output / "data.json").read_bytes())
require(
    (manifest["model"], manifest["model_revision"], manifest["device"]) ==
    (model, revision, "cpu"),
    "model revision or device",
)
require(set(manifest["datasets"]) == {"enwik8_512", "code_512"}, "prompts")
for name, item in manifest["datasets"].items():
    require((item["tokens"], item["layers"]) == (512, 24), f"{name} geometry")
    for dtype, frame_bytes in (("bf16", 65_536), ("fp8", 32_768)):
        metadata = item[dtype]
        raw = (output / f"{name}.{dtype}").read_bytes()
        require(metadata["frame_bytes"] == frame_bytes, f"{name} {dtype} frame size")
        require(len(raw) == metadata["bytes"] == 96 * frame_bytes, f"{name} {dtype} length")
        require(hashlib.sha256(raw).hexdigest() == metadata["sha256"], f"{name} {dtype} SHA-256")
    scales_raw = (output / f"{name}.fp8scales").read_bytes()
    scales = json.loads(scales_raw)
    require(len(scales_raw) == item["fp8_scales_bytes"], f"{name} FP8 scales length")
    require(len(scales) == 48 and all(math.isfinite(x) and x > 0 for x in scales), f"{name} FP8 scales")
print("Qwen2.5-0.5B: both 512-token prompts passed BF16 and FP8 file validation")
PY
