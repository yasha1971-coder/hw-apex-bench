#!/usr/bin/env bash
set -euo pipefail

if (( $# != 6 )); then
    echo 'Usage: prepare.sh STEP0 MISA_SRC STEP9 STEP11 SILESIA WORK' >&2
    exit 2
fi
here=$(cd -- "$(dirname -- "$0")" && pwd)
step0=$(realpath -- "$1")
misa=$(realpath -- "$2")
step9=$(realpath -- "$3")
step11=$(realpath -- "$4")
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
    cd "$step9"
    awk '$2=="bench" || $2=="bench.cpp" || $2=="v4.cpp"' "$here/../fast2-step9/build.sha256" | sha256sum -c --status
)
(
    cd "$step11/archives"
    awk '$2=="silesia-distance-4" || $2=="silesia-misa"' "$here/../fast2-step11/archives.sha256" | sha256sum -c --status
)
ln -sfn "$step9/bench" "$work/baseline-bench"
ln -sfn "$step11/archives/silesia-distance-4" "$work/archives/silesia-distance-4"
ln -sfn "$step11/archives/silesia-misa" "$work/archives/silesia-misa"

python3 - "$step9/bench.cpp" "$work/bench.cpp" <<'PY'
from pathlib import Path
import sys

original, generated = map(Path, sys.argv[1:])
code = original.read_text()
anchors = {
    '#include "wide_copy.h"': '#include "wide_copy.h"\n'
        'bool group2_decode(const uint8_t*, size_t, uint8_t*, size_t);\n'
        'bool group4_decode(const uint8_t*, size_t, uint8_t*, size_t);',
    '        else if (v4)':
        '        else if (variant == "group2") valid = group2_decode(archive.data(), archive.size(), output.data(), length);\n'
        '        else if (variant == "group4") valid = group4_decode(archive.data(), archive.size(), output.data(), length);\n'
        '        else if (v4)',
}
for old, new in anchors.items():
    if code.count(old) != 1:
        raise ValueError(f"unexpected measurement harness anchor: {old}")
    code = code.replace(old, new)
generated.write_text(code)
PY

flags=(-O3 -DNDEBUG -std=c++17 -mavx2)
includes=(-I"$step0/aceapex/src" -I"$misa/include" -I"$here/../fast2-step9" -I"$here/../fast2-step7" -I"$here/../fast2-step3")
g++ "${flags[@]}" "${includes[@]}" -c "$here/group_copy.cpp" -o "$work/group_copy.o"
g++ "${flags[@]}" "${includes[@]}" "$work/bench.cpp" "$step9/v4.cpp" "$work/group_copy.o" \
    "$step0/build-ace/libaceapex.a" "$step0/build-misa/libmisa77.a" -lzstd -pthread -o "$work/group-bench"
g++ "${flags[@]}" "$here/guard_check.cpp" "$work/group_copy.o" -o "$work/guard-check"

{
    taskset -c 0 "$work/baseline-bench" measure "$source" "$work/archives/silesia-distance-4" wide 0
    for variant in group2 group4; do
        taskset -c 0 "$work/group-bench" measure "$source" "$work/archives/silesia-distance-4" "$variant" 0
    done
    taskset -c 0 "$work/baseline-bench" measure "$source" "$work/archives/silesia-misa" misa 0
} >"$work/roundtrip.tsv"
python3 "$here/verify_edges.py" "$work/guard-check" "$work/archives/silesia-distance-4" "$work/edges" >"$work/edge-checks.txt"
(
    cd "$work/archives"
    sha256sum silesia-distance-4 silesia-misa
) >"$work/archives.sha256"
(
    cd "$work"
    sha256sum baseline-bench group-bench guard-check group_copy.o bench.cpp
) >"$work/build.sha256"
{
    date -u
    uname -sr
    g++ --version | sed -n '1p'
    perf --version
    printf 'cpu0 governor: '
    cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor
} >"$work/toolchain.txt"
