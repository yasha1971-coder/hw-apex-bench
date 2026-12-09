#!/usr/bin/env bash
set -euo pipefail

if (( $# != 3 && $# != 6 )); then
    echo 'Usage: run.sh WORK_DIRECTORY CPU controls|measure' >&2
    exit 2
fi
here=$(cd -- "$(dirname -- "$0")" && pwd)
work=$(realpath "$1")
cpu=$2
mode=$3
export BLOSC_NTHREADS=1
export PYTHONHASHSEED=0
lock=/run/lock/ovh-bench.lock
mkdir -p "$work/logs" "$work/chunks"
(cd "$here"; sha256sum -c author.sha256)

boundary() {
    date -u +%FT%TZ
    cat /proc/loadavg
    nproc
}

loaded() {
    awk '{exit !($1 > 1.0)}' "$1"
}

if [[ $mode == controls ]]; then
    {
        uname -srm
        lscpu | awk -F: '/^Model name|^CPU\(s\)|^CPU family|^Thread\(s\) per core/{print}'
        gcc --version | head -n 1
        g++ --version | head -n 1
        "$work/blosc1/bin/python" --version
        printf 'Pinned CPU %s\n' "$cpu"
    } >"$work/logs/host.txt"
    library=$("$work/blosc1/bin/python" -c 'import numcodecs.blosc as b; print(b.__file__)')
    nm --defined-only "$library" | awk '$NF ~ /(^|_)(un)?shuffle_(avx2|sse2)/' \
        >"$work/logs/blosc1-simd.txt"
    test -s "$work/logs/blosc1-simd.txt"
    for op in save cross; do
        for backend in blosc1 blosc2; do
            taskset -c "$cpu" "$work/$backend/bin/python" "$here/measure.py" "$op" "$backend" \
                "$here/author.py" "$work/chunks" "$work/logs/$backend-$op.json" \
                >"$work/logs/$backend-$op.log" 2>&1
        done
    done
elif [[ $mode == measure ]]; then
    for round in 1 2; do
        order=(blosc1 blosc2)
        if (( round == 2 )); then order=(blosc2 blosc1); fi
        for backend in "${order[@]}"; do
            label="$work/logs/$backend-round$round"
            attempt=0
            while true; do
                (( ++attempt ))
                if flock "$lock" taskset -c "$cpu" bash "$0" "$work" "$cpu" locked "$backend" "$round" "$attempt"; then
                    cp "$label-attempt$attempt.json" "$label.json"
                    cp "$label-attempt$attempt.log" "$label.log"
                    printf '%s CLEAN attempt %s\n' "$label" "$attempt"
                    break
                else
                    status=$?
                    if (( status != 73 )); then exit "$status"; fi
                fi
                printf '%s LOADED attempt %s\n' "$label" "$attempt"
                sleep 8
            done
        done
    done
elif [[ $mode == locked && $# == 6 ]]; then
    backend=$4
    prefix="$work/logs/$backend-round$5-attempt$6"
    boundary >"$prefix-start.txt"
    if loaded <(sed -n '2p' "$prefix-start.txt"); then exit 73; fi
    "$work/$backend/bin/python" "$here/measure.py" measure "$backend" \
        "$here/author.py" "$work/chunks" "$prefix.json" >"$prefix.log" 2>&1
    boundary >"$prefix-end.txt"
    if loaded <(sed -n '2p' "$prefix-end.txt"); then exit 73; fi
else
    exit 2
fi
