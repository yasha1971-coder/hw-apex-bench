#!/usr/bin/env bash
set -euo pipefail
src=$(cd -- "$(dirname -- "$0")" && pwd)
work=$(realpath -m "${1:?usage: reproduce.sh WORK STEP1_WORK STEP2_WORK STEP3_WORK ACE_SOURCE ZSTD_SOURCE}")
step1=$(realpath "${2:?}")
step2=$(realpath "${3:?}")
step3=$(realpath "${4:?}")
ace=$(realpath "${5:?}")
zstd=$(realpath "${6:?}")
mkdir -p "$work/exchange/payload"
bash "$src/prepare-disk.sh" "$work" "$step3"
cd "$work"
(cd "$step3"; rg '  (plans\.json|expected\.json\.gz)$' "$src/../nbd1-step3/EVIDENCE.sha256" | sha256sum --strict -c -)
cp "$step3/plans.json" "$step3/expected.json.gz" "$src/../nbd1-step2/images.sha256" \
    "$src/guest.py" exchange/payload/
bash "$src/build-readers.sh" "$work" "$step1" "$step2" "$ace" "$zstd"
python3 "$src/build-initramfs.py" "$work" "$src" "$step3"
bash "$src/launch-guest.sh" "$work" > qemu.log 2>&1 &
vm=$!
cleanup() {
    if kill -0 "$vm" 2>/dev/null && [[ -s exchange/ready.json ]]; then
        python3 "$src/run_step5.py" shutdown "$work"
        wait "$vm"
    fi
}
trap cleanup EXIT
for _ in $(seq 1 300); do
    if [[ -s qemu.pid && $(cat qemu.pid) == "$vm" && -s exchange/ready.json ]]; then break; fi
    kill -0 "$vm"
    sleep .1
done
[[ -s qemu.pid && $(cat qemu.pid) == "$vm" && -s exchange/ready.json ]]
python3 "$src/run_step5.py" collect "$work"
python3 "$src/report.py" "$work"
gzip -nc receipts.jsonl > receipts.jsonl.gz
sha256sum RESULTS.md results.json receipts.jsonl.gz io-probes.jsonl controls.tsv \
    guest.json reader-build.sha256 > EVIDENCE.sha256
