#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C OMP_NUM_THREADS=1

work=$(realpath -- "$1")
input=$(realpath -- "$2")
prior_receipt=${3-}
if [[ -n $prior_receipt ]]; then prior_receipt=$(realpath -- "$prior_receipt"); fi
evidence=$(dirname -- "$(realpath -- "$0")")
lock="$HOME/yasha-context/tools/bench-lock"
cd "$work"

if [[ ! -e smoke.ok ]]; then
    mkdir -p smoke
    head -c 1048576 "$input" >smoke/smoke.bin
    ln -sfn "$work/tb/turbobench.ini" smoke/turbobench.ini
    (
        cd smoke
        bash "$lock" --timeout 3600 --who HW-KANZI8-1-smoke -- \
            taskset -c 0 "$work/tb/turbobench" smoke.bin -U -i1,1 -C3 \
            -ekanzi,8,9/aceapex,21,22/bsc,0e0
        awk -F '\t' '
            NR == 1 {next}
            $3 <= 0 || $4 <= 0 || $14 !~ /^[[:space:]]*$/ {exit 1}
            {result[$6" "$7]++}
            END {
                if (NR != 6 || !result["kanzi 8"] || !result["kanzi 9"] ||
                    !result["aceapex 21"] || !result["aceapex 22"] || !result["bsc 0"]) exit 1
            }
        ' smoke.bin.tbb
        "$work/r66-cli" c smoke.bin r66.arc
        "$work/r66-cli" d r66.arc r66.out
        cmp -- smoke.bin r66.out
    ) >smoke.log 2>&1
    touch smoke.ok
fi

bash "$evidence/run.sh" "$work" "$input" pieces whole
python3 "$evidence/summarize.py" "$work/runs" >turbobench.json

if [[ ! -e r66-pass.ok ]]; then
    until awk '{exit !($1 < .30)}' /proc/loadavg; do sleep 12; done
    bash "$lock" --timeout 3600 --who HW-KANZI8-1-r66-cli -- \
        bash -c '
            set -e
            receipt() { date -u; cat /proc/loadavg; nproc; }
            foreign() { top -b -n2 -d0.2 -w120 | awk '"'"'/^ *PID / {sample++; next} sample == 2 && $1 ~ /^[0-9]+$/ && $9 + 0 > 10 && $12 != "top"'"'"'; }
            receipt >r66-start.txt
            foreign >r66-foreign-start.txt
            awk '"'"'NR == 2 {exit !($1 < .30)}'"'"' r66-start.txt
            [[ ! -s r66-foreign-start.txt ]]
            rc=0
            taskset -c 0 python3 "$1/r66.py" "$2" "$3" "$4" >r66.json 2>r66-progress.log || rc=$?
            receipt >r66-end.txt
            foreign >r66-foreign-end.txt
            [[ ! -s r66-foreign-end.txt ]] && exit "$rc"
            exit 4
        ' _ "$evidence" "$work" "$input" "$prior_receipt"
    touch r66-pass.ok
fi
