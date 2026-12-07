#!/usr/bin/env bash
set -euo pipefail
src=$(cd -- "$(dirname -- "$0")" && pwd)
work=$(realpath -m "${1:?usage: reproduce.sh WORK STEP3_WORK}")
prior=$(realpath "${2:?}")
[[ $work != "$prior" ]]
mkdir -p "$work"
cd "$work"
for path in trips.sqlite ace7.axn ace8.axn zstd3.zst zstd19.zst trips.64KiB.sqlite.xz ace-prepared.so zstd-seekable.so tools traces.json step2-images.sha256 step2-build-info.txt plans.json expected.json.gz; do
    ln -sfn "$prior/$path" "$path"
done
cp "$src/../nbd1-step3/EVIDENCE.sha256" step3-evidence.sha256
grep -E '  (plans\.json|expected\.json\.gz)$' step3-evidence.sha256 | sha256sum --strict -c -
gzip -dc expected.json.gz > expected.json
export NBD1_HOST_NETNS=$(readlink /proc/self/ns/net)
unshare --user --map-root-user --net --mount --propagation private python3 "$src/tcp_io.py" "$work"
python3 "$src/probe.py" collect "$work"
python3 "$src/run_step4.py" collect "$work"
python3 "$src/report.py" "$work"
gzip -nc receipts.jsonl > receipts.jsonl.gz
gzip -nc channel-receipts.jsonl > channel-receipts.jsonl.gz
{
    date -u +%FT%TZ
    uname -r
    tc -V
    nbdkit --version
    python3 -c 'import nbd,sqlite3; print("libnbd", nbd.NBD().get_version()); print("SQLite", sqlite3.sqlite_version)'
    lscpu | awk -F: '/^Model name:|^CPU\(s\):|^Thread\(s\) per core:|^Core\(s\) per socket:/ {print}'
    cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor
} > host.txt
sha256sum RESULTS.md controls.tsv results.json receipts.jsonl.gz \
    channel-receipts.jsonl.gz host.txt > EVIDENCE.sha256
