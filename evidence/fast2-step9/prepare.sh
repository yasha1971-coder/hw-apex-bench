#!/usr/bin/env bash
set -euo pipefail

if (( $# != 6 )); then
    echo 'Usage: prepare.sh STEP0 MISA_SOURCE STEP3 STEP7 SILESIA STEP9' >&2
    exit 2
fi
here=$(cd -- "$(dirname -- "$0")" && pwd)
step0=$(realpath -- "$1")
misa=$(realpath -- "$2")
step3=$(realpath -- "$3")
step7=$(realpath -- "$4")
source=$(realpath -- "$5")
mkdir -p -- "$6"
work=$(realpath -- "$6")
mkdir -p "$work/archives" "$work/edges"

[[ $(git -C "$step0/aceapex" rev-parse HEAD) == 90ebb29ca7f100802cec5ca57e5e2868d6c1aac6 ]]
[[ $(git -C "$misa" rev-parse HEAD) == 8d437fe4222ea83d3cccfd14067d209139ceb679 ]]
git -C "$step0/aceapex" diff --quiet HEAD
git -C "$misa" diff --quiet HEAD
printf 'a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2  %s\n' "$source" | sha256sum -c --status
(
    cd "$step7"
    awk '$2=="bench.cpp" || $2=="transcode"' build.sha256 | sha256sum -c --status
    cd archives
    awk '$2=="silesia-fast8-cap" || $2=="silesia-misa"' ../archives.sha256 | sha256sum -c --status
)

previous=$(dirname "$here")
flags=(-O3 -DNDEBUG -std=c++17 -mavx2)
python3 "$here/reparse_source.py" "$previous/fast2-step6/optimal.cpp" "$work/reparse.cpp"
g++ "${flags[@]}" "$work/reparse.cpp" -o "$work/reparse"
for point in fast8-cap misa; do
    ln -sfn "$step7/archives/silesia-$point" "$work/archives/silesia-$point"
done
"$work/reparse" "$source" "$work/archives/silesia-fast8-cap" "$work/archives" >"$work/candidates.jsonl"
python3 - "$work" "$step7/transcode" <<'PY'
import json
from pathlib import Path
import subprocess
import sys

work, transcode = map(Path, sys.argv[1:])
variants = [json.loads(line) for line in (work / "candidates.jsonl").read_text().splitlines()]
limit = 211947520 * 426 // 1000

def select(row):
    return (row["work_units"] + row["tokens"], -row["quartets"], row["stored_bytes"])

eligible = [r for r in variants if r["stored_bytes"] <= limit]
if not eligible:
    for row in variants:
        path = work / "archives" / f"silesia-{row['point']}"
        output = path.with_suffix(".v4")
        subprocess.run([transcode, path, output], stdout=subprocess.DEVNULL, check=True)
        row.update(v4_bytes=output.stat().st_size)
    eligible = [r for r in variants if r["v4_bytes"] <= limit]
    selected = min(eligible or variants, key=select if eligible else lambda r: r["v4_bytes"])
    selected["format"] = "v4"
    selected["measured_bytes"] = selected["v4_bytes"]
else:
    selected = min(eligible, key=select)
    selected["format"] = "v3"
    selected["measured_bytes"] = selected["stored_bytes"]
archives = work / "archives"
target = archives / f"silesia-{selected['point']}"
archive = archives / "silesia-paired"
archive.unlink(missing_ok=True)
archive.symlink_to(target.with_suffix(".v4") if selected["format"] == "v4" else target)
(work / "selected.json").write_text(json.dumps({"selected": selected, "candidates": variants}) + "\n")
PY

python3 - "$step7/bench.cpp" "$work/bench.cpp" "$previous/fast2-step7/v4.cpp" "$work/v4.cpp" <<'PY'
from pathlib import Path
import sys

original, target, old_v4, local_v4 = map(Path, sys.argv[1:])
bench = original.read_text()
for before, after in (
    ('#include "v4.h"', '#include "v4.h"\n#include "wide_copy.h"'),
    ('        else if (v4)', '        else if (variant == "wide") valid = wide_copy_decode(archive.data(), archive.size(), output.data(), length);\n        else if (v4)'),
):
    if bench.count(before) != 1:
        raise RuntimeError(f"harness anchor differs: {before}")
    bench = bench.replace(before, after)
target.write_text(bench)
v4 = old_v4.read_text()
before = "        copy32(dst, literals);\n        dst += ll;"
if v4.count(before) != 1:
    raise RuntimeError("v4 literal copy anchor differs")
local_v4.write_text(v4.replace(before, "        if (ll <= 16) std::memcpy(dst, literals, 16);\n        else copy32(dst, literals);\n        dst += ll;"))
PY

g++ "${flags[@]}" -I"$step0/aceapex/src" -I"$misa/include" -I"$here" -I"$previous/fast2-step7" -I"$step3" \
    "$work/bench.cpp" "$work/v4.cpp" "$here/wide_copy.cpp" "$step0/build-ace/libaceapex.a" \
    "$step0/build-misa/libmisa77.a" -lzstd -pthread -o "$work/bench"
export FAST2_PAGE_LOG="$work/buffer-pages.tsv"
{
    for pair in fast8-cap:stock fast8-cap:wide misa:misa; do
        printf '%s\t' "${pair%:*}"
        "$work/bench" measure "$source" "$work/archives/silesia-${pair%:*}" "${pair#*:}" 0
    done
    if [[ $(jq -r '.selected.format' "$work/selected.json") == v3 ]]; then
        "$work/bench" measure "$source" "$work/archives/silesia-paired" stock 0
        "$work/bench" measure "$source" "$work/archives/silesia-paired" wide 0
    else
        "$work/bench" measure "$source" "$work/archives/silesia-paired" v4 0
    fi
} >"$work/roundtrip.tsv"
(
    unset FAST2_PAGE_LOG
    python3 "$here/verify_edges.py" "$work/bench" "$work/archives/silesia-fast8-cap" "$work/edges"
) >"$work/edge-checks.txt"
(
    cd "$work/archives"
    sha256sum silesia-fast8-cap silesia-misa silesia-paired
) >"$work/archives.sha256"
(
    cd "$work"
    sha256sum bench bench.cpp v4.cpp reparse reparse.cpp
) >"$work/build.sha256"
