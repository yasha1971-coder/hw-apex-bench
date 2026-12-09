#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C OMP_NUM_THREADS=1

if (( $# != 4 )); then
    echo 'Usage: run-suite.sh TURBOBENCH_TREE SILESIA FAST2_RUN_PY WORK' >&2
    exit 2
fi
tree=$(realpath -- "$1")
source=$(realpath -- "$2")
frozen=$(realpath -- "$3")
work=$(realpath -- "$4")
here=$(cd -- "$(dirname -- "$0")" && pwd)
cd "$work"
exec 9>suite.lock
flock -n 9
(cd "$tree" && sha256sum -c "$work/turbobench.sha256")
sha256sum -c paired.sha256
printf 'a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2  %s\n' "$source" | sha256sum -c --status

if [[ ! -s tb-smoke.ok ]]; then
    mkdir -p smoke
    python3 - <<'PY'
from pathlib import Path
import random

seed = random.Random(9)
sample = seed.randbytes(16384)
Path("smoke/input.bin").write_bytes(sample * 8 + seed.randbytes(131072))
PY
    (
        cd smoke
        ln -sfn "$tree/turbobench.ini" turbobench.ini
        bash "$HOME/yasha-context/tools/bench-lock" --who HW-FAST9-1-smoke -- \
            timeout 60 taskset -c 0 "$tree/turbobench" input.bin -C3 -t0 -T0 -i1,1 \
                -eaceapex,9,8/misa77,3,5/zstd,3/lz4,1
    ) >tb-smoke.log 2>&1
    printf 'ok\n' >tb-smoke.ok
fi

if [[ ! -s tb-selected.txt ]]; then
    bash "$here/run-tb.sh" "$tree" "$source" "$work"
fi
python3 "$here/paired.py" "$work" "$source" "$frozen"
