#!/usr/bin/env bash
set -euo pipefail
if [[ $# != 2 ]]; then echo 'usage: run-one.sh LEVEL ATTEMPT'; exit 2; fi
level=$1
attempt=$2
case "$level" in 1|3|9) ;; *) exit 2;; esac
[[ "$attempt" =~ ^[0-9]+$ ]]
root=$(pwd -P)
receipt="$root/receipts/L${level}-A${attempt}"
mkdir -p "$root/receipts"
mkdir "$receipt"
input="$root/data/zstd-$level.parquet"
binary="$root/target/release/arrow-zstd-pages"
cpu=2

boundary() {
    dest=$1
    {
        date -u --iso-8601=ns
        cat /proc/loadavg
        nproc
        cat /sys/devices/system/cpu/cpu${cpu}/cpufreq/scaling_governor 2>/dev/null || true
        cat /sys/devices/system/cpu/cpu${cpu}/cpufreq/scaling_cur_freq 2>/dev/null || true
        ps -eo pid,user,pcpu,comm --sort=-pcpu | head -15 || true
    } > "$dest"
}

exec 9>/run/lock/ovh-bench.lock
flock -x 9
boundary "$receipt/start.txt"
load_start=$(awk 'NR==2 {print $1}' "$receipt/start.txt")
if ! awk -v x="$load_start" 'BEGIN {exit !(x<0.30)}'; then
    echo 'BLOCKED: start load1 >= 0.30' > "$receipt/status.txt"
    exit 3
fi
{
    uname -a
    lscpu
    taskset -c "$cpu" bash -c 'taskset -pc $$'
    "$root/rust-toolchain/bin/rustc" -Vv
    "$root/rust-toolchain/bin/cargo" -Vv
    sha256sum "$binary" "$root/Cargo.lock" "$input"
} > "$receipt/passport.txt"
set +e
taskset -c "$cpu" "$binary" bench "$input" "$level" 5 > "$receipt/timing.tsv" 2> "$receipt/stderr.txt"
status=$?
set -e
boundary "$receipt/end.txt"
load_end=$(awk 'NR==2 {print $1}' "$receipt/end.txt")
sha256sum "$input" > "$receipt/input-after.sha256"
if (( status != 0 )); then
    echo "FAIL: decoder status $status" > "$receipt/status.txt"
    exit "$status"
fi
if ! awk -v a="$load_start" -v b="$load_end" 'BEGIN {exit !(a<=1.0 && b<=1.0)}'; then
    echo 'LOADED: short boundary load1 > 1.0' > "$receipt/status.txt"
    exit 4
fi
python3 "$root/analyze.py" "$receipt/timing.tsv" > "$receipt/summary.json"
if ! python3 -c 'import json,sys; sys.exit(not json.load(open(sys.argv[1]))["pass_all"])' "$receipt/summary.json"; then
    echo 'A/A FAIL: both backend gates required' > "$receipt/status.txt"
    exit 5
fi
echo 'CLEAN: byte-exact and A/A PASS' > "$receipt/status.txt"
