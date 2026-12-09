#!/usr/bin/env bash
set -euo pipefail

if (( $# != 7 )); then
    echo 'Usage: prepare.sh STEP0 MISA_SOURCE STEP3 STEP4 STEP6 SILESIA STEP7' >&2
    exit 2
fi
here=$(cd -- "$(dirname -- "$0")" && pwd)
step0=$(realpath -- "$1")
misa=$(realpath -- "$2")
step3=$(realpath -- "$3")
step4=$(realpath -- "$4")
step6=$(realpath -- "$5")
source=$(realpath -- "$6")
mkdir -p -- "$7"
work=$(realpath -- "$7")
mkdir -p "$work/archives" "$work/edges"

[[ $(git -C "$step0/aceapex" rev-parse HEAD) == 90ebb29ca7f100802cec5ca57e5e2868d6c1aac6 ]]
[[ $(git -C "$misa" rev-parse HEAD) == 8d437fe4222ea83d3cccfd14067d209139ceb679 ]]
git -C "$step0/aceapex" diff --quiet HEAD
git -C "$misa" diff --quiet HEAD
printf 'a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2  %s\n' "$source" | sha256sum -c --status
(
    cd "$step6/archives"
    cat "$step6/archives.sha256" "$step6/optimal-archives.sha256" | sha256sum -c --status
)
(
    cd "$step4"
    awk '$2=="bench.cpp"' build.sha256 | sha256sum -c --status
)

python3 - "$step4/bench.cpp" "$work/bench.cpp" <<'PY'
from pathlib import Path
import sys

original, output = map(Path, sys.argv[1:])
bench = original.read_text()
for before, after in (
    ('#include "short_copy.h"', '#include "v4.h"\n#include <memory>'),
    ('    auto run = [&] {', '    std::unique_ptr<fast2_v4::Archive> v4;\n'
                            '    if (variant == "v4") v4 = std::make_unique<fast2_v4::Archive>(archive.data(), archive.size(), length);\n'
                            '    auto run = [&] {'),
    ('else if (variant == "short") valid = short_copy_decode(archive.data(), archive.size(), output.data(), length);',
     'else if (v4) { v4->decode(output.data()); valid = true; }'),
):
    if bench.count(before) != 1:
        raise SystemExit(f"timing harness anchor changed: {before}")
    bench = bench.replace(before, after)
output.write_text(bench)
PY

flags=(-O3 -DNDEBUG -std=c++17 -mavx2)
g++ "${flags[@]}" -Wall -Wextra -Werror "$here/transcode.cpp" "$here/v4.cpp" -o "$work/transcode"
g++ "${flags[@]}" -I"$step0/aceapex/src" -I"$misa/include" -I"$here" -I"$step3" \
    "$work/bench.cpp" "$here/v4.cpp" "$step0/build-ace/libaceapex.a" "$step0/build-misa/libmisa77.a" \
    -lzstd -pthread -o "$work/bench"
for point in stock misa fast8-cap fast8-both optimal-bytes optimal-branches; do
    ln -sfn "$step6/archives/silesia-$point" "$work/archives/silesia-$point"
done
for pair in fast8-cap:cap optimal-bytes:bytes optimal-branches:branches; do
    "$work/transcode" "$work/archives/silesia-${pair%:*}" "$work/archives/silesia-v4-${pair#*:}" \
        >"$work/${pair#*:}-parse.json"
done
{
    for point in stock misa fast8-cap fast8-both optimal-bytes optimal-branches v4-cap v4-bytes v4-branches; do
        variant=stock
        if [[ $point == misa ]]; then variant=misa; elif [[ $point == v4-* ]]; then variant=v4; fi
        printf '%s\t' "$point"
        "$work/bench" measure "$source" "$work/archives/silesia-$point" "$variant" 0
    done
} >"$work/roundtrip.tsv"
python3 "$here/verify_edges.py" "$work/bench" "$work/edges" >"$work/edge-checks.txt"

(
    cd "$work/archives"
    sha256sum silesia-* >"$work/archives.sha256"
)
(
    cd "$work"
    sha256sum bench transcode bench.cpp >build.sha256
)
