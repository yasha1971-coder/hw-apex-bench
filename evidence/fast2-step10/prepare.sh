#!/usr/bin/env bash
set -euo pipefail

if (( $# != 3 )); then
    echo 'Usage: prepare.sh STEP9 SILESIA STEP10' >&2
    exit 2
fi
here=$(cd -- "$(dirname -- "$0")" && pwd)
step9=$(realpath -- "$1")
source=$(realpath -- "$2")
mkdir -p -- "$3"
work=$(realpath -- "$3")
mkdir -p "$work/archives"

printf 'a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2  %s\n' "$source" | sha256sum -c --status
(
    cd "$step9"
    awk '$2=="bench" || $2=="reparse.cpp"' build.sha256 | sha256sum -c --status
    cd archives
    sha256sum -c --status ../archives.sha256
)
ln -sfn "$step9/bench" "$work/bench"
for point in fast8-cap misa paired; do
    ln -sfn "$step9/archives/silesia-$point" "$work/archives/silesia-$point"
done

python3 "$here/distance_source.py" "$step9/reparse.cpp" "$work/distance.cpp"
g++ -O3 -DNDEBUG -std=c++17 -mavx2 -I"$here" "$work/distance.cpp" -o "$work/distance"
"$work/distance" "$source" "$work/archives/silesia-fast8-cap" "$work/archives" >"$work/candidates.jsonl"
cmp "$work/archives/silesia-distance-0" "$work/archives/silesia-paired"

python3 - "$work" <<'PY'
import hashlib
import json
from pathlib import Path
import sys
work = Path(sys.argv[1])
archives = work / "archives"

def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()

seen = {sha(archives / "silesia-paired"): "silesia-paired"}
variants = [json.loads(line) for line in (work / "candidates.jsonl").read_text().splitlines()]
for row in variants:
    name = f'silesia-{row["point"]}'
    path = archives / name
    row["sha256"] = digest = sha(path)
    row["distinct_archive"] = seen.setdefault(digest, name)
    if name != row["distinct_archive"]:
        path.unlink()
        path.symlink_to(row["distinct_archive"])
(work / "candidates.json").write_text(json.dumps(variants, indent=2) + "\n")
PY

{
    printf 'misa\t'
    "$work/bench" measure "$source" "$work/archives/silesia-misa" misa 0
    for point in paired distance-0 distance-1 distance-2 distance-4 distance-8; do
        for decoder in stock wide; do
            printf '%s\t' "$point"
            "$work/bench" measure "$source" "$work/archives/silesia-$point" "$decoder" 0
        done
    done
} >"$work/roundtrip.tsv"
(
    cd "$work/archives"
    sha256sum silesia-paired silesia-misa silesia-distance-*
) >"$work/archives.sha256"
(
    cd "$work"
    sha256sum bench distance distance.cpp
) >"$work/build.sha256"
