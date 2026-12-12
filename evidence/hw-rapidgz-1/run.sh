#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 6 ]]; then
  echo 'usage: run.sh PYTHON BENCH_LOCK CPU RAW_CHR1 REGION_WORK WORK' >&2
  exit 2
fi
python=$1 lock=$2 cpu=$3 raw=$4 region=$5 work=$6
bench=$(dirname -- "$(realpath -- "$0")")/bench.py
mkdir -p -- "$work"
mkdir -- "$work/run-in-progress"
trap 'rc=$?; printf "%s\n" "$rc" > "$work/exit-status"; rmdir "$work/run-in-progress"; exit "$rc"' EXIT
test ! -e "$work/accepted"

if [[ ! -s "$work/manifest.json" ]]; then
  bash "$lock" --who HW-RAPIDGZ-1-prepare -- taskset -c "$cpu" \
    "$python" "$bench" prepare "$raw" "$region" "$work"
fi

aa_failures=0
for ((attempt = 1; attempt <= 60; attempt++)); do
  attempt_dir=$(mktemp -d "$work/attempt.XXXXXX")
  ln -s -- "$(realpath "$work")"/{chr1.gz,manifest.json,offsets.txt,262144.gztool,4194304.gztool} "$attempt_dir/"
  rc=0
  bash "$lock" --timeout 900 --who HW-RAPIDGZ-1-timing -- taskset -c "$cpu" bash -c '
    set -uo pipefail
    snapshot() {
      date -u +%FT%TZ
      cat /proc/loadavg
      nproc
    }
    clean() { awk "\$1 <= 1.0 {ok=1} END {exit !ok}" /proc/loadavg; }
    snapshot > "$5/start.log"
    clean || exit 75
    rc=0
    "$1" "$2" time "$3" "$4" "$5" || rc=$?
    snapshot > "$5/end.log"
    if [[ $rc != 0 && $rc != 76 ]]; then exit "$rc"; fi
    clean || exit 75
    exit "$rc"
  ' _ "$python" "$bench" "$raw" "$region" "$attempt_dir" > "$attempt_dir/run.log" 2>&1 || rc=$?
  printf '%s\n' "$rc" > "$attempt_dir/exit-status"
  case $rc in
    0) printf '%s\n' "$attempt_dir" > "$work/accepted"; exit 0 ;;
    3|75) sleep 60 ;;
    76) ((aa_failures += 1)); if ((aa_failures >= 2)); then exit "$rc"; fi ;;
    *) cat -- "$attempt_dir/run.log" >&2; exit "$rc" ;;
  esac
done
exit 75
