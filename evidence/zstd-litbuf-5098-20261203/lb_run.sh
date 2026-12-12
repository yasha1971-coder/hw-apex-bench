#!/usr/bin/env bash
# lb_run.sh - ZSTD-LITBUF-5098 measurement (HW-APEX-BENCH CALIBRATION 03.12): 7 decoder builds (build.sh) x 18 cells
# (silesia.ref, enwik8 x levels 1 3 19 x modes oneshot / stream / stable), 9 rounds; in each round of a cell the 7 builds run
# once each in a random order (seeded), pinned to CPU 2; one run = zd_bench's median of 5 decodes after a warm-up. A quiet check
# (load1 < 0.3, no process > 10 % CPU in a 3 s top sample) before every cell. Output: one LBRUN line per run (cell, round,
# build, seconds, MB/s, sha256-16, sizeof DCtx). The OVH-BENCH lock is taken per cell (fd form, released between cells, so other
# measurements interleave). FILES / LEVELS select a part (each part under run_template's 60-min watchdog).
# Usage: [ROUNDS=9] [FILES="silesia.ref.tar enwik8"] [LEVELS="1 3 19"] lb_run.sh <out dir of build.sh>
set -uo pipefail
O=$1; R=${ROUNDS:-9}; RANDOM=20261203; FILES=${FILES:-silesia.ref.tar enwik8}; LEVELS=${LEVELS:-1 3 19}
exec 9</run/lock/ovh-bench.lock
B=(lb64 lb4k lb16k lb64k lb64k_aa lb128k presplit)
declare -A WANT; WANT[silesia.ref.tar]=$(sha256sum < "$HOME/golden/mixed/silesia.ref.tar" | cut -c1-16); WANT[enwik8]=$(sha256sum < "$HOME/golden/text/enwik8" | cut -c1-16)
echo "env $(date -u +%FT%TZ) $(lscpu | sed -n 's/^Model name: *//p') nproc $(nproc) gcc $(gcc -dumpfullversion) want silesia ${WANT[silesia.ref.tar]} enwik8 ${WANT[enwik8]}"
for b in "${B[@]}"; do echo "bin $b $(sha256sum < "$O/bin/$b" | cut -c1-16)"; done
busy() { top -b -n 2 -d 3 -w 512 | awk '/^ *PID /{f++; next} f==2 && $9+0 > 10 && $12 != "top" {print $1" "$2" "$9"% "$12}'; }
quiet() { local i b l; for i in $(seq 180); do l=$(cut -d' ' -f1 /proc/loadavg); b=$(busy)
    if awk -v l="$l" 'BEGIN{exit !(l<0.3)}' && [ -z "$b" ]; then return 0; fi; sleep 7; done
  echo "STOP not quiet after 30 min: load1 $(cut -d' ' -f1 /proc/loadavg) busy: $(busy | tr '\n' ';')"; exit 2; }
for f in $FILES; do for lv in $LEVELS; do for m in oneshot stream stable; do
  flock 9; quiet; echo "QUIET $f.$lv.$m $(date -u +%FT%TZ) load1 $(cut -d' ' -f1 /proc/loadavg)"
  for r in $(seq $R); do
    ord=("${B[@]}"); for ((i=${#ord[@]}-1; i>0; i--)); do j=$((RANDOM % (i+1))); t=${ord[$i]}; ord[$i]=${ord[$j]}; ord[$j]=$t; done
    for b in "${ord[@]}"; do
      out=$(taskset -c 2 "$O/bin/$b" "$O/frames/$f.$lv.zst" $m 5 2>&1) || out="ERR	ERR	ERR	ERR"
      printf 'LBRUN\t%s\t%s\t%s\t%s\t%s\t%s\n' "$f" "$lv" "$m" "$r" "$b" "$out"
    done
  done
  flock -u 9
done; done; done
echo "end $(date -u +%FT%TZ) load $(cut -d' ' -f1-3 /proc/loadavg)"
