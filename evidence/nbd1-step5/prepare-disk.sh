#!/usr/bin/env bash
set -euo pipefail
work=$(realpath -m "${1:?usage: prepare-disk.sh WORK STEP3_WORK}")
prior=$(realpath "${2:?}")
[[ $work != "$prior" ]]
mkdir -p "$work"
cd "$work"
if [[ -f data.ext4 ]]; then exit 0; fi
stage=$(mktemp -d "$work/disk-input.XXXXXX")
disk=$(mktemp "$work/ext4.XXXXXX")
cleanup() {
    rm -f -- "$stage/trips.sqlite" "$stage/ace7.axn" "$stage/zstd3.zst" "$disk"
    rmdir -- "$stage"
}
trap cleanup EXIT
for file in trips.sqlite ace7.axn zstd3.zst; do
    ln -L "$prior/$file" "$stage/$file"
done
truncate -s 2300M "$disk"
mkfs.ext4 -q -F -m 0 -O '^has_journal' -E lazy_itable_init=0 -d "$stage" "$disk"
mv -- "$disk" "$work/data.ext4"
