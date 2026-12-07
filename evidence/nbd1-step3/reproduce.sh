#!/usr/bin/env bash
set -euo pipefail
src=$(cd -- "$(dirname -- "$0")" && pwd)
work=$(realpath -m "${1:?usage: reproduce.sh WORK STEP2_WORK}")
prior=$(realpath "${2:?}")
[[ $work != "$prior" ]]
mkdir -p "$work"
cd "$work"
for path in trips.sqlite ace7.axn ace8.axn zstd3.zst zstd19.zst trips.64KiB.sqlite.xz ace-prepared.so zstd-seekable.so tools traces.json; do
    ln -sfn "$prior/$path" "$path"
done
cp "$src/../nbd1-step2/images.sha256" step2-images.sha256
cp "$src/../nbd1-step2/build-info.txt" step2-build-info.txt
python3 "$src/nbd_io.py" "$work"
python3 "$src/workload.py" "$work"
python3 "$src/run_step3.py" collect "$work"
python3 "$src/run_step3.py" report "$work"
gzip -nc receipts.jsonl > receipts.jsonl.gz
gzip -nc xz-receipts.jsonl > xz-receipts.jsonl.gz
gzip -nc expected.json > expected.json.gz
{
    date -u +%FT%TZ
    uname -r
    lscpu | awk -F: '/^Model name:|^CPU\(s\):|^Thread\(s\) per core:|^Core\(s\) per socket:/ {print}'
    cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor
    python3 -c 'import nbd,sqlite3; print("libnbd", nbd.NBD().get_version()); print("SQLite", sqlite3.sqlite_version)'
    nbdkit --version
} > host.txt
sha256sum RESULTS.md controls.tsv query-plans.json plans.json expected.json.gz results.json \
    receipts.jsonl.gz xz-receipts.jsonl.gz host.txt > EVIDENCE.sha256
