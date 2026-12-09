#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C

if (( $# != 2 && $# != 4 )); then
    echo 'Usage: controls.sh WORK_DIRECTORY CPU' >&2
    exit 2
fi
here=$(cd -- "$(dirname -- "$0")" && pwd)
work=$(realpath "$1")
cpu=$2
bin="$work/lzbench/lzbench"
out="$work/controls"
lock=/run/lock/ovh-bench.lock
codecs=zstd,3/lz4frame,1/brotli,3/xz,1/bsc1/zlib,3/misa77,3/kanzi,1/aceapex_fast,3/aceapex,11
mkdir -p "$out"

boundary() {
    date -u +%FT%TZ
    cat /proc/loadavg
    nproc
}

if [[ $# == 4 && $3 == locked ]]; then
    run=$4
    boundary >"$out/$run.before"
    if awk 'NR==2 {exit !($1>1)}' "$out/$run.before"; then exit 73; fi
    ulimit -v 1048576
    timeout --kill-after=5s 360s "$bin" -x -I1 -T1 -t0,0 -i1,1 -b16 -o4 -qq "-e$codecs" \
        "$out/$run.bin" >"$out/$run.csv" 2>"$out/$run.stderr"
    boundary >"$out/$run.after"
    if awk 'NR==2 {exit !($1>1)}' "$out/$run.after"; then exit 73; fi
    exit 0
fi

python3 "$here/generate.py" "$out/pass1.bin" >"$out/seed.json"
python3 "$here/generate.py" "$out/pass2.bin" >"$out/repeat-seed.json"
cmp "$out/pass1.bin" "$out/pass2.bin"
cmp "$out/seed.json" "$out/repeat-seed.json"
for run in pass1 pass2; do
    attempt=0
    while true; do
        (( ++attempt ))
        if flock "$lock" taskset -c "$cpu" bash "$0" "$work" "$cpu" locked "$run"; then
            printf '%s accepted on attempt %s\n' "$run" "$attempt"
            break
        else
            rc=$?
            if (( rc != 73 )); then exit "$rc"; fi
        fi
        printf '%s outside load gate on attempt %s\n' "$run" "$attempt"
        sleep 8
    done
done

zstd=$(command -v zstd)
"$zstd" --version >"$out/zstd-cli.txt"
sha256sum "$zstd" >>"$out/zstd-cli.txt"
head -c 16384 "$out/pass1.bin" | "$zstd" -q --check -1 -c >"$out/checksummed.zst"
"$zstd" -t "$out/checksummed.zst" >"$out/checksum-intact.log" 2>&1
python3 - "$out/checksummed.zst" "$out/bad-checksum.zst" <<'PY'
from pathlib import Path
import sys
frame = Path(sys.argv[1]).read_bytes()
assert frame[:4] == bytes.fromhex("28b52ffd") and frame[4] & 4
Path(sys.argv[2]).write_bytes(frame[:-1] + bytes((frame[-1] ^ 1,)))
PY
if "$zstd" -t "$out/bad-checksum.zst" >"$out/checksum-reject.log" 2>&1; then
    echo 'Checksum mismatch was accepted' >&2
    exit 1
fi
rg -i 'checksum' "$out/checksum-reject.log" | rg -i 'match|invalid|error'
