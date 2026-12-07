#!/usr/bin/env bash
set -euo pipefail
src=$(cd -- "$(dirname -- "$0")" && pwd)
work=$(realpath -m "${1:?usage: reproduce.sh WORK STEP0_WORK STEP1_WORK ACE_SOURCE ZSTD_SOURCE}")
step0=$(realpath "${2:?}")
step1=$(realpath "${3:?}")
mkdir -p "$work"
bash "$src/build.sh" "$work" "${4:?}" "${5:?}" "$step1"
cd "$work"
ln -sfn "$step0/trips.sqlite" "$step0/trips.64KiB.sqlite.xz" "$step0/traces.json" "$step0/tools" .
ln -sfn "$step1/ace64.axn" "$step1/aceapex-region.so" .
for level in 5 6 7 8 11; do
    [[ -e ace$level.axn ]] || ./pack-ace 65536 trips.sqlite "ace$level.axn" "$level"
done
for level in 3 19; do
    [[ -e zstd$level.zst ]] || ./pack-zstd trips.sqlite "zstd$level.zst" "$level"
done
sha256sum trips.sqlite trips.64KiB.sqlite.xz ace64.axn ace{5,6,7,8,11}.axn zstd{3,19}.zst > images.sha256
bash "$src/check-exports.sh" "$work"
python3 "$src/checksum-test.py" "$work"
python3 "$src/measure.py" collect "$work"
python3 "$src/measure.py" report "$work" "$work"
