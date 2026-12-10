#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C OMP_NUM_THREADS=1

work=$(realpath -- "$1")
source=$(realpath -- "$2")
stock=$(realpath -- "$3")
cd "$work"
test -f probe.ok
[[ $(jq -er .bytes optimal.json) -le 81418208 ]]
mkdir -p grid

run_point() {
    local window=$1 weight=$2 floor=$3 key
    key="w${window}-l${weight}-m${floor}"
    if [[ -e grid/$key.ok ]]; then return; fi
    bash "$HOME/yasha-context/tools/bench-lock" --timeout 7200 --who "HW-MISA5-1-$key" -- \
        bash -c '
            set -e
            { date -u; cat /proc/loadavg; nproc; } >"grid/$3.start"
            taskset -c 0 ./parse "$1" "$2" "grid/$3.archive" "$4" "$5" "$6" \
                >"grid/$3.json" 2>"grid/$3.progress"
            taskset -c 0 ./verify "$1" "grid/$3.archive" >"grid/$3.roundtrip"
            { date -u; cat /proc/loadavg; nproc; } >"grid/$3.end"
        ' _ "$source" "$stock" "$key" "$window" "$floor" "$weight"
    local bytes
    bytes=$(jq -er .bytes "grid/$key.json")
    [[ $bytes -eq $(stat -c %s -- "grid/$key.archive") ]]
    sha256sum "grid/$key.archive" >"grid/$key.sha256"
    touch "grid/$key.ok"
    printf '%s %s B\n' "$key" "$bytes"
}

if [[ $# == 6 ]]; then
    run_point "$4" "$5" "$6"
    exit 0
fi
printf 'w1024-l0-m5 %s B\n' "$(jq -er .bytes optimal.json)"
for window in 256 1024; do
    for weight in 0 1 2; do
        if [[ $window == 1024 && $weight == 0 ]]; then continue; fi
        run_point "$window" "$weight" 5
    done
done
touch grid.ok
