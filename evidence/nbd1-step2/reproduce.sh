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
sha256sum --strict -c - <<'SHA'
1cab652605d1b9538c54b1a2bac05965d7cbc18570ad2c7034adbbc1c7aa8e7c  trips.sqlite
9404093c33a92f8af40b3fb238c9e011dfe69a45b3c6eaced70f55d76b79ab70  traces.json
9ac94b9e81965fb5ef11e087341039ac88931a9b24897bb0c5424e47011ea450  ace64.axn
c7471c6df971de6399f85b4e48c6b5a36274d5d3de68f0bb8342827a4dc2d060  aceapex-region.so
SHA
builds=$(mktemp -d "$work/pack.XXXXXX")
for level in 5 6 7 8 11; do
    if [[ ! -e ace$level.axn ]]; then
        ./pack-ace 65536 trips.sqlite "$builds/ace$level.axn" "$level"
        mv "$builds/ace$level.axn" "ace$level.axn"
    fi
done
for level in 3 19; do
    if [[ ! -e zstd$level.zst ]]; then
        ./pack-zstd trips.sqlite "$builds/zstd$level.zst" "$level"
        mv "$builds/zstd$level.zst" "zstd$level.zst"
    fi
done
rmdir "$builds"
sha256sum trips.sqlite trips.64KiB.sqlite.xz ace64.axn ace{5,6,7,8,11}.axn zstd{3,19}.zst > images.sha256
bash "$src/check-exports.sh" "$work"
python3 "$src/checksum-test.py" "$work"
python3 "$src/measure.py" collect "$work"
cp "$src/CALIBRATION.md" "$work/CALIBRATION.md"
gzip -nc receipts.jsonl > receipts.jsonl.gz
gzip -nc profile.jsonl > profile.jsonl.gz
{
    date -u +%FT%TZ
    uname -r
    lscpu | awk -F: '/^Model name:|^CPU\(s\):|^Thread\(s\) per core:|^Core\(s\) per socket:/ {print}'
    cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor
    dpkg-query -W nbdkit libnbd0 python3-libnbd libzstd1:amd64
} > host.txt
python3 "$src/measure.py" report "$work" "$work"
sha256sum RESULTS.md results.json receipts.jsonl.gz profile.jsonl.gz exports.tsv \
    checksum-tests.tsv images.sha256 build-info.txt host.txt > EVIDENCE.sha256
