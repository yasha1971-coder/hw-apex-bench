#!/usr/bin/env bash
set -euo pipefail

here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
lock=${OVH_BENCH_LOCK:-/run/lock/ovh-bench.lock}
exec 9<"$lock"
flock -w "${OVH_LOCK_WAIT_SECONDS:-1800}" 9
boundary() {
    printf 'OVH %s %s\n' "$1" "$(date -u --iso-8601=seconds)"
    cat /proc/loadavg
    nproc
    local snapshot
    snapshot=$(LC_ALL=C top -b -d 0.3 -n 2 -w 120 | awk '/^top -/{out=""} {out=out $0 ORS} END{printf "%s",out}')
    printf '%s\n' "$snapshot" | awk 'NR <= 7 || ($1 ~ /^[0-9]+$/ && $9 + 0 > 10)'
    if printf '%s\n' "$snapshot" | awk '$1 ~ /^[0-9]+$/ && $9 + 0 > 10 && $12 != "top" {busy=1} END{exit !busy}'; then
        printf 'OVH %s LOADED: process above 10 percent CPU\n' "$1" >&2
        return 1
    fi
}
if ! boundary start; then exit 75; fi
trap 'status=$?; if ! boundary end && (( status == 0 )); then status=76; fi; exit "$status"' EXIT

load_one_minute=$(cut -d' ' -f1 /proc/loadavg)
awk -v load_one_minute="$load_one_minute" 'BEGIN {exit !(load_one_minute < 0.30)}' || {
    printf 'Load admission refused, load1=%s (requires <0.30)\n' "$load_one_minute" >&2
    exit 75
}
python3 "$here/bench.py" "$@"
