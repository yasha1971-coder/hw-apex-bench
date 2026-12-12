#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
if [[ $# != 6 ]]; then
    echo 'Usage: run.sh PYTHON BENCH_LOCK CPU RAW_CHR1 REGION_WORK WORK' >&2
    exit 2
fi
python=$1 lock=$2 cpu=$3 raw=$4 region=$5 work=$6
bench=$(dirname -- "$(realpath -- "$0")")/bench.py
mkdir -p -- "$work"
mkdir -- "$work/run-in-progress"
trap 'rc=$?; printf "%s\n" "$rc" > "$work/exit-status"; rmdir "$work/run-in-progress"; exit "$rc"' EXIT
test ! -e "$work/accepted"

if [[ ! -s $work/manifest.json ]]; then
    bash "$lock" --who HW-ADAPT-MEAS-1-prepare -- taskset -c "$cpu" \
        "$python" "$bench" prepare "$raw" "$region" "$work"
fi

aa_failures=0
for ((attempt = 1; attempt <= 60; attempt++)); do
    attempt_dir=$(mktemp -d "$work/attempt.XXXXXX")
    rc=0
    bash "$lock" --timeout 900 --who HW-ADAPT-MEAS-1-timing -- taskset -c "$cpu" bash -c '
        set -uo pipefail
        snapshot() {
            date -u +%FT%TZ
            cat /proc/loadavg
            nproc
        }
        clean() { awk "\$1 <= 1.0 {ok=1} END {exit !ok}" /proc/loadavg; }
        snapshot > "$6/start.log"
        clean || exit 75
        rc=0
        "$1" "$2" time "$3" "$4" "$5" "$6/timings.jsonl" || rc=$?
        snapshot > "$6/end.log"
        if [[ $rc != 0 && $rc != 76 ]]; then exit "$rc"; fi
        clean || exit 75
        exit "$rc"
    ' _ "$python" "$bench" "$raw" "$region" "$work" "$attempt_dir" > "$attempt_dir/run.log" 2>&1 || rc=$?
    printf '%s\n' "$rc" > "$attempt_dir/exit-status"
    case $rc in
        0) printf '%s\n' "$attempt_dir" > "$work/accepted"; exit 0 ;;
        3|75) sleep 45 ;;
        76) ((aa_failures += 1)); if ((aa_failures >= 2)); then exit "$rc"; fi ;;
        *) cat -- "$attempt_dir/run.log" >&2; exit "$rc" ;;
    esac
done
exit 75
