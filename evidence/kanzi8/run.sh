#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C OMP_NUM_THREADS=1

gate_cpu() {
    top -b -n2 -d0.2 -w120 | awk '/^ *PID / {sample++; next} sample == 2 && $1 ~ /^[0-9]+$/ && $9 + 0 > 10 && $12 != "top"'
}

if [[ ${1-} == --locked ]]; then
    shift
    tree=$1 input=$2 dir=$3 mode=$4 points=$5
    cd "$dir"
    ln -s "$input" silesia.tar
    ln -s "$tree/turbobench.ini" turbobench.ini
    { date -u; cat /proc/loadavg; nproc; } >start.txt
    gate_cpu >foreign-start.txt
    if [[ -s foreign-start.txt ]] || ! awk 'NR == 2 {exit !($1 < .30)}' start.txt; then
        echo WAIT >status.txt
        exit 4
    fi
    args=(silesia.tar -U -i1,3 -C3 "-e$points")
    if [[ $mode == pieces ]]; then args+=(-b8m); fi
    printf '%s\n' "taskset -c 0 turbobench ${args[*]}" >command.txt
    start=$SECONDS
    rc=0
    taskset -c 0 "$tree/turbobench" "${args[@]}" >stdout.txt 2>stderr.txt || rc=$?
    elapsed=$((SECONDS - start))
    { date -u; cat /proc/loadavg; nproc; } >end.txt
    gate_cpu >foreign-end.txt
    printf 'elapsed_seconds=%s\nexit_code=%s\n' "$elapsed" "$rc" >run.txt
    if (( rc != 0 )) || [[ ! -s silesia.tar.tbb ]]; then echo ERROR >status.txt; exit 6; fi
    if [[ -s foreign-end.txt ]] || { (( elapsed <= 300 )) && ! awk 'NR == 2 {exit !($1 <= 1.0)}' end.txt; }; then
        echo LOADED >status.txt
        exit 4
    fi
    echo CLEAN >status.txt
    exit 0
fi

work=$(realpath -- "$1")
input=$(realpath -- "$2")
evidence=$(dirname -- "$(realpath -- "$0")")
shift 2
printf 'a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2  %s\n' "$input" | sha256sum -c --status
mkdir -p "$work/runs"

trial() {
    local key=$1 mode=$2 points=$3 dir rc
    if [[ -s $work/runs/$key.selected ]]; then return; fi
    while true; do
        until awk '{exit !($1 < .30)}' /proc/loadavg; do sleep 12; done
        dir=$(mktemp -d "$work/runs/$key-XXXXXX")
        rc=0
        bash "$HOME/yasha-context/tools/bench-lock" --timeout 3600 --who "HW-KANZI8-1-$key" -- \
            bash "$evidence/run.sh" --locked "$work/tb" "$input" "$dir" "$mode" "$points" || rc=$?
        if (( rc == 0 )); then
            printf '%s\n' "${dir##*/}" >"$work/runs/$key.selected"
            printf '%s CLEAN %s\n' "$key" "${dir##*/}"
            return
        fi
        printf '%s retry rc=%d %s\n' "$key" "$rc" "${dir##*/}"
        if (( rc != 3 && rc != 4 )); then return "$rc"; fi
        sleep 12
    done
}

for mode in "$@"; do
    [[ $mode == whole || $mode == pieces ]]
    accepted=false
    for number in 1 2 3; do
        trial "$mode-aa${number}a" "$mode" 'kanzi,8'
        trial "$mode-aa${number}b" "$mode" 'kanzi,8'
        if python3 "$evidence/summarize.py" aa "$work/runs" "$mode" "$number"; then
            printf '%s\n' "$number" >"$work/runs/$mode-aa.accepted"
            accepted=true
            break
        else
            rc=$?
            if (( rc != 5 )); then exit "$rc"; fi
        fi
    done
    if [[ $accepted != true ]]; then echo "$mode A/A failed" >&2; exit 5; fi
    trial "$mode-peers" "$mode" 'kanzi,9/bsc,0e0'
    trial "$mode-bwt" "$mode" 'aceapex,22'
    trial "$mode-cm" "$mode" 'aceapex,21'
done
