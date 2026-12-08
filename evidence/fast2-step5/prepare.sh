#!/usr/bin/env bash
set -euo pipefail

if (( $# != 5 )); then
    echo 'Usage: prepare.sh STEP0_SCRATCH STEP1_SCRATCH STEP4_SCRATCH SILESIA STEP5_SCRATCH' >&2
    exit 2
fi

here=$(cd -- "$(dirname -- "$0")" && pwd)
prior=$(realpath -- "$1")
step1=$(realpath -- "$2")
step4=$(realpath -- "$3")
source=$(realpath -- "$4")
work=$(realpath -m -- "$5")
mkdir -p -- "$work/archives"
[[ $(git -C "$prior/aceapex" rev-parse HEAD) == 90ebb29ca7f100802cec5ca57e5e2868d6c1aac6 ]]
[[ -z $(git -C "$prior/aceapex" status --porcelain --untracked-files=no) ]]
(
    cd -- "$step4"
    awk '$2=="bench"' build.sha256 | sha256sum -c --status
)
(
    cd -- "$step1/archives"
    awk '$2=="silesia-misa3" || $2=="silesia-ace7"' "$step1/archives.sha256" | sha256sum -c --status
)

ln -sfn -- "$step1/archives/silesia-ace7" "$work/archives/silesia-stock"
ln -sfn -- "$step1/archives/silesia-misa3" "$work/archives/silesia-misa"
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$prior" python3 "$here/reparse.py" \
    "$source" "$work/archives/silesia-stock" "$work/archives" >"$work/encoder-stats.json"

g++ -O3 -DNDEBUG -std=c++17 -I"$prior/aceapex/src" "$here/verify_v3.cpp" \
    "$prior/build-ace/libaceapex.a" -lzstd -pthread -o "$work/verify_v3"
"$work/verify_v3" "$source" "$work/archives/"silesia-{stock,cap32,merge,both} >"$work/roundtrip.tsv"
"$step4/bench" measure "$source" "$work/archives/silesia-misa" misa 0 >>"$work/roundtrip.tsv"
(
    cd -- "$work/archives"
    sha256sum silesia-{stock,cap32,merge,both,misa} >"$work/archives.sha256"
)
(
    cd -- "$step4"
    sha256sum bench >"$work/bench.sha256"
)
