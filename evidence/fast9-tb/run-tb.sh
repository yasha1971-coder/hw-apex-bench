#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C OMP_NUM_THREADS=1

if [[ ${1-} == --locked ]]; then
    shift
    tree=$1; dir=$2; input=$3
    cd "$dir"
    ln -s "$input" silesia.tar
    ln -s "$tree/turbobench.ini" turbobench.ini

    date -u >start.txt
    initial=$(cat /proc/loadavg)
    printf '%s\n' "$initial" >>start.txt
    nproc >>start.txt
    top -b -n2 -d0.2 -w120 >top-start.txt
    foreign() {
        awk '/^ *PID / {sample++; next} sample == 2 && $1 ~ /^[0-9]+$/ && $9 + 0 > 10 && $12 != "top"' "$1"
    }
    foreign top-start.txt >foreign-start.txt
    if ! awk -v value="${initial%% *}" 'BEGIN { exit !(value < .30) }' || [[ -s foreign-start.txt ]]; then
        printf 'WAIT\n' >status.txt
        exit 4
    fi

    printf '%s\n' 'taskset -c 0 turbobench silesia.tar -U -i1,3 -C3 -eaceapex,9,8/misa77,3,5/zstd,3/lz4,1' >command.txt
    start=$SECONDS
    set +e
    taskset -c 0 "$tree/turbobench" silesia.tar -U -i1,3 -C3 \
        -eaceapex,9,8/misa77,3,5/zstd,3/lz4,1 >stdout.txt 2>stderr.txt
    rc=$?
    set -e
    elapsed=$((SECONDS - start))
    date -u >end.txt
    final=$(cat /proc/loadavg)
    printf '%s\n' "$final" >>end.txt
    nproc >>end.txt
    top -b -n2 -d0.2 -w120 >top-end.txt
    foreign top-end.txt >foreign-end.txt
    printf 'elapsed_seconds=%s\nexit_code=%s\n' "$elapsed" "$rc" >run.txt
    if (( rc != 0 )); then
        printf 'ERROR\n' >status.txt
        exit "$rc"
    fi
    if [[ -s foreign-end.txt ]] || { (( elapsed <= 300 )) && ! awk -v value="${final%% *}" 'BEGIN { exit !(value <= 1) }'; }; then
        printf 'LOADED\n' >status.txt
        exit 4
    fi
    printf 'CLEAN\n' >status.txt
    exit 0
fi

if (( $# != 3 )); then
    echo 'Usage: run-tb.sh TURBOBENCH_TREE SILESIA WORK' >&2
    exit 2
fi
tree=$(realpath -- "$1")
input=$(realpath -- "$2")
work=$(realpath -- "$3")
script=$(realpath -- "$0")
printf 'a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2  %s\n' "$input" | sha256sum -c --status
while true; do
    until awk '{exit !($1 < .30)}' /proc/loadavg; do sleep 12; done
    dir=$(mktemp -d "$work/tb-attempt-XXXXXX")
    if bash "$HOME/yasha-context/tools/bench-lock" --who HW-FAST9-1-TurboBench -- \
        bash "$script" --locked "$tree" "$dir" "$input"; then
        printf '%s\n' "${dir##*/}" >"$work/tb-selected.txt"
        exit 0
    else
        rc=$?
        if (( rc != 3 && rc != 4 )); then exit "$rc"; fi
    fi
    sleep 12
done
