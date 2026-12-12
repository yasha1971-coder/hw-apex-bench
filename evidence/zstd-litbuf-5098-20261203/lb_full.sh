#!/usr/bin/env bash
# lb_full.sh - the full ZSTD-LITBUF-5098 run: 6 parts (file x level), each through run_template.sh (CALIBRATION gate, 60-min
# watchdog, STATUS), ROUNDS=9; logs full_<file>_<level>.log (overwritten). Usage: lb_full.sh
set -uo pipefail
B=$(cd "$(dirname "$0")" && pwd); RT=$HOME/pubrepo/.wk/cm1/scripts/run_template.sh
for f in silesia.ref.tar enwik8; do for lv in 1 3 19; do
  L=$B/full_${f}_$lv.log
  CALIB=$HOME/yasha-context/HW-APEX-BENCH/CALIBRATION.md RUN_DIR=$B/run_${f}_$lv bash "$RT" ZSTD-LITBUF-5098 -- \
    env ROUNDS=9 FILES=$f LEVELS=$lv bash "$B/lb_run.sh" "$B/out" > "$L" 2>&1
  echo "part $f $lv rc $? lines $(grep -c LBRUN "$L")"
done; done
