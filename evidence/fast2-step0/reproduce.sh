#!/usr/bin/env bash
set -euo pipefail

if (( $# != 7 )); then
    echo 'Usage: reproduce.sh {build|speed-inputs|size-inputs|aa|speed|perf} WORK ACE_SOURCE MISA_SOURCE SILESIA DEV2 DEV2_LOCK' >&2
    exit 2
fi

here=$(cd -- "$(dirname -- "$0")" && pwd)
mode=$1
work=$(realpath -m -- "$2")
ace=$(realpath -- "$3")
misa=$(realpath -- "$4")
silesia=$(realpath -- "$5")
dev2=$(realpath -- "$6")
input_lock=$(realpath -- "$7")

check_pin() {
    local repo=$1 revision=$2
    [[ $(git -C "$repo" rev-parse HEAD) == "$revision" ]]
    [[ -z $(git -C "$repo" status --porcelain --untracked-files=no) ]]
}

prepare() {
    local corpus=$1 input=$2 codec=$3 level=$4
    local archive="$work/archives/$corpus-$codec$level"
    if [[ ! -s $archive ]]; then
        nice -n 15 "$work/fast2" prepare "$input" "$archive.tmp" "$codec" "$level" >>"$work/prepare.tsv"
        mv -- "$archive.tmp" "$archive"
    fi
}

mkdir -p -- "$work/archives"
case "$mode" in
    build)
        check_pin "$ace" 90ebb29ca7f100802cec5ca57e5e2868d6c1aac6
        check_pin "$misa" 8d437fe4222ea83d3cccfd14067d209139ceb679
        cmake -S "$ace" -B "$work/build-ace" -DCMAKE_BUILD_TYPE=Release -DACEAPEX_BUILD_CLI=OFF -DACEAPEX_BWT=OFF
        cmake --build "$work/build-ace" -j2
        cmake -S "$misa" -B "$work/build-misa" -DCMAKE_BUILD_TYPE=Release -DMISA77_BUILD_CLI=OFF -DMISA77_BUILD_TESTS=OFF
        cmake --build "$work/build-misa" -j2
        g++ -O3 -DNDEBUG -std=c++17 -mavx2 -I"$ace/src" -I"$misa/include" "$here/fast2.cpp" \
            "$work/build-ace/libaceapex.a" "$work/build-misa/libmisa77.a" -lzstd -pthread -o "$work/fast2"
        ;;
    speed-inputs)
        python3 "$here/count.py" --check-inputs "$silesia" "$dev2" "$input_lock" >"$work/inputs.json"
        prepare silesia "$silesia" ace 1
        prepare silesia "$silesia" ace 3
        prepare silesia "$silesia" misa 3
        ;;
    size-inputs)
        python3 "$here/count.py" --check-inputs "$silesia" "$dev2" "$input_lock" >"$work/inputs.json"
        for corpus in silesia dev2; do
            input=$silesia
            if [[ $corpus == dev2 ]]; then input=$dev2; fi
            for level in 3 4 7 8; do prepare "$corpus" "$input" ace "$level"; done
            for level in 3 5 6; do prepare "$corpus" "$input" misa "$level"; done
        done
        python3 "$here/count.py" "$work/archives/"{silesia,dev2}-ace{3,4,7,8} >"$work/counts.jsonl"
        (cd -- "$work/archives" && sha256sum -- *) >"$work/archives.sha256"
        ;;
    aa|speed|perf)
        python3 "$here/run.py" "$mode" "$work/fast2" "$silesia" "$work/archives" "$work/measurements.jsonl"
        ;;
    *) echo "Unknown phase: $mode" >&2; exit 2 ;;
esac
