#!/usr/bin/env bash
set -euo pipefail

if (( $# != 2 )); then
    echo 'Usage: prepare_optimal.sh SILESIA STEP6' >&2
    exit 2
fi
here=$(cd -- "$(dirname -- "$0")" && pwd)
source=$(realpath -- "$1")
work=$(realpath -- "$2")
(
    cd -- "$work/archives"
    sha256sum -c --status "$work/archives.sha256"
)
PYTHONDONTWRITEBYTECODE=1 python3 "$here/rewrite_fast8.py" --cap-only \
    "$source" "$work/archives/silesia-stock" "$work/archives/silesia-fast8-cap" >"$work/cap-stats.json"
g++ -std=c++17 -O3 -Wall -Wextra -Werror "$here/optimal.cpp" -o "$work/optimal"
"$work/optimal" "$source" "$work/archives/silesia-stock" "$work/archives" >"$work/optimal-stats.jsonl"
"$work/verify_v3" "$source" "$work/archives/"silesia-{fast8-cap,optimal-bytes,optimal-branches} >"$work/optimal-roundtrip.tsv"
(
    cd -- "$work/archives"
    sha256sum silesia-{fast8-cap,optimal-bytes,optimal-branches} >"$work/optimal-archives.sha256"
)
python3 - "$work" <<'PY'
import json
from pathlib import Path
import sys

work = Path(sys.argv[1])
first = json.loads((work / "encoder-stats.json").read_text())
cap = json.loads((work / "cap-stats.json").read_text())
optimal, branches = (json.loads(line) for line in (work / "optimal-stats.jsonl").read_text().splitlines())
if cap["stored_bytes"] + first["merge_added_bytes"] != first["stored_bytes"]:
    raise ValueError("Cap-only bytes disagree with merge accounting")
if optimal["stored_bytes"] > cap["stored_bytes"] or optimal["stored_bytes"] > branches["stored_bytes"]:
    raise ValueError("Byte optimum exceeded a feasible parse")
for row in (cap | {"point": "fast8-cap"}, optimal, branches):
    if row["stored_bytes"] <= first["ceiling_bytes"]:
        print(row["point"])
PY
