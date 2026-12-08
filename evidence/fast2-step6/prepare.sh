#!/usr/bin/env bash
set -euo pipefail

if (( $# != 6 )); then
    echo 'Usage: prepare.sh STEP0 STEP1 STEP4 STEP5 SILESIA STEP6' >&2
    exit 2
fi

here=$(cd -- "$(dirname -- "$0")" && pwd)
prior=$(realpath -- "$1")
step1=$(realpath -- "$2")
step4=$(realpath -- "$3")
step5=$(realpath -- "$4")
source=$(realpath -- "$5")
work=$(realpath -m -- "$6")
mkdir -p -- "$work/archives"

[[ $(git -C "$prior/aceapex" rev-parse HEAD) == 90ebb29ca7f100802cec5ca57e5e2868d6c1aac6 ]]
[[ -z $(git -C "$prior/aceapex" status --porcelain --untracked-files=no) ]]
(
    cd -- "$step4"
    sha256sum -c --status "$step5/bench.sha256"
)
(
    cd -- "$step1/archives"
    awk '$2=="silesia-ace8" || $2=="silesia-misa3"' "$step1/archives.sha256" | sha256sum -c --status
)
(
    cd -- "$step5/archives"
    awk '$2=="silesia-both"' "$step5/archives.sha256" | sha256sum -c --status
)
ln -sfn -- "$step1/archives/silesia-ace8" "$work/archives/silesia-stock"
ln -sfn -- "$step1/archives/silesia-misa3" "$work/archives/silesia-misa"
ln -sfn -- "$step5/archives/silesia-both" "$work/archives/silesia-fast7-both"

PYTHONDONTWRITEBYTECODE=1 python3 "$here/rewrite_fast8.py" \
    "$source" "$work/archives/silesia-stock" "$work/archives/silesia-fast8-both" >"$work/encoder-stats.json"

g++ -O3 -DNDEBUG -std=c++17 -I"$prior/aceapex/src" "$here/../fast2-step5/verify_v3.cpp" \
    "$prior/build-ace/libaceapex.a" -lzstd -pthread -o "$work/verify_v3"
"$work/verify_v3" "$source" "$work/archives/"silesia-{stock,fast7-both,fast8-both} >"$work/roundtrip.tsv"
"$step4/bench" measure "$source" "$work/archives/silesia-misa" misa 0 >>"$work/roundtrip.tsv"
(
    cd -- "$work/archives"
    sha256sum silesia-{stock,fast7-both,fast8-both,misa} >"$work/archives.sha256"
)
cp -- "$step5/bench.sha256" "$work/bench.sha256"
