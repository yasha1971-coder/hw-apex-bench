#!/usr/bin/env bash
set -euo pipefail

if (( $# != 6 )); then
    echo 'Usage: prepare.sh STEP0_SCRATCH MISA_SOURCE STEP1_SCRATCH STEP3_SCRATCH SILESIA STEP4_SCRATCH' >&2
    exit 2
fi

here=$(cd -- "$(dirname -- "$0")" && pwd)
prior=$(realpath -- "$1")
misa=$(realpath -- "$2")
step1=$(realpath -- "$3")
step3=$(realpath -- "$4")
source=$(realpath -- "$5")
work=$(realpath -m -- "$6")
mkdir -p -- "$work/edges"
[[ $(git -C "$prior/aceapex" rev-parse HEAD) == 90ebb29ca7f100802cec5ca57e5e2868d6c1aac6 ]]
[[ $(git -C "$misa" rev-parse HEAD) == 8d437fe4222ea83d3cccfd14067d209139ceb679 ]]
[[ -z $(git -C "$prior/aceapex" status --porcelain --untracked-files=no) ]]
[[ -z $(git -C "$misa" status --porcelain --untracked-files=no) ]]
(
    cd -- "$step3"
    awk '$2=="bench.cpp"' build.sha256 | sha256sum -c --status
)

fast_archive="$step1/archives/silesia-ace7"
misa_archive="$step1/archives/silesia-misa3"
{
    printf '%s  %s\n' "$(jq -r .source_sha256 "$step3/token-stats.json")" "$source"
    printf '%s  %s\n' "$(jq -r .fast7_sha256 "$step3/token-stats.json")" "$fast_archive"
    printf '%s  %s\n' "$(jq -r .misa77_sha256 "$step3/token-stats.json")" "$misa_archive"
} | sha256sum -c --status

python3 - "$step3" "$work" <<'PY'
from pathlib import Path
import sys

previous, work = map(Path, sys.argv[1:])
bench = (previous / 'bench.cpp').read_text()
for before, after in (('"compact.h"', '"short_copy.h"'), ('"compact"', '"short"'),
                      ('compact_decode(', 'short_copy_decode(')):
    assert bench.count(before) == 1, before
    bench = bench.replace(before, after)
(work / 'bench.cpp').write_text(bench)

runner = (previous / 'run_compact.py').read_text()
before = '''    archive = options.compact if point == "compact" else options.archives / (
        "silesia-misa3" if point == "misa" else "silesia-ace7")'''
assert runner.count(before) == 1
runner = runner.replace(before, '''    archive = options.archives / (
        "silesia-misa3" if point == "misa" else "silesia-ace7")''')
runner = runner.replace('"compact": 89_205_586', '"short": 88_580_614')
runner = runner.replace('("stock", "compact", "misa")', '("stock", "short", "misa")')
runner = runner.replace('"archives", "compact", "log"', '"archives", "log"')
runner = runner.replace('Run the compact-format comparison', 'Run the short-copy comparison')
(work / 'run_short.py').write_text(runner)
PY

flags=(-O3 -DNDEBUG -std=c++17 -mavx2 -I"$prior/aceapex/src" -I"$misa/include" -I"$here" -I"$step3")
g++ "${flags[@]}" -c "$here/short_copy.cpp" -o "$work/short_copy.o"
g++ "${flags[@]}" "$work/bench.cpp" "$work/short_copy.o" "$prior/build-ace/libaceapex.a" \
    "$prior/build-misa/libmisa77.a" -lzstd -pthread -o "$work/bench"

python3 "$here/coverage.py" "$fast_archive" >"$work/coverage.json"
{
    "$work/bench" measure "$source" "$fast_archive" stock 0
    "$work/bench" measure "$source" "$fast_archive" short 0
    "$work/bench" measure "$source" "$misa_archive" misa 0
} >"$work/roundtrip.tsv"

# Exercise terminal sizes immediately around the tail, first hot-run room,
# and first block boundary with archives made by the pinned stock encoder.
sizes=(159 160 161 319 320 321 1048575 1048576 1048577)
python3 - "$work/edges" "${sizes[@]}" <<'PY'
from pathlib import Path
from random import Random
import sys

out = Path(sys.argv[1])
pattern = bytes(Random(107).randbytes(93))
for size in map(int, sys.argv[2:]):
    (out / f'{size}.bin').write_bytes((pattern * (size // len(pattern) + 1))[:size])
PY
(
    unset FAST2_PAGE_LOG
    for size in "${sizes[@]}"; do
        fixture="$work/edges/$size.bin"
        archive="$work/edges/$size.axf"
        "$work/bench" prepare "$fixture" "$archive" ace 7 >/dev/null
        printf '%s\t' "$size"
        "$work/bench" measure "$fixture" "$archive" short 0
    done
) >"$work/edge-roundtrip.tsv"

(
    cd -- "$work"
    sha256sum bench bench.cpp short_copy.o run_short.py >build.sha256
)
