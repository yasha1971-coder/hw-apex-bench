#!/usr/bin/env bash
set -euo pipefail
cd "${1:?usage: check-exports.sh WORK}"
work=$PWD
bin="$work/tools/usr/bin"
mkdir -p "$work/export-checks"
sha256sum --strict -c images.sha256
expected=$(awk '$2 == "trips.sqlite" {print $1}' images.sha256)
[[ $expected == 1cab652605d1b9538c54b1a2bac05965d7cbc18570ad2c7034adbbc1c7aa8e7c ]]

check_export() (
    local name=$1 block=$2
    shift 2
    local dir server mount_worker
    dir=$(mktemp -d "$work/export-checks/$name.XXXXXX")
    mkdir "$dir/mount"
    nbdkit -f -r -U "$dir/nbd.sock" "$@" > "$dir/nbdkit.log" 2>&1 &
    server=$!
    cleanup() {
        if mountpoint -q "$dir/mount"; then fusermount3 -u "$dir/mount" || true; fi
        kill "$server" 2>/dev/null || true
        wait "$server" 2>/dev/null || true
    }
    trap cleanup EXIT
    for i in $(seq 1 50); do
        [[ -S "$dir/nbd.sock" ]] && break
        kill -0 "$server"
        sleep .1
    done
    python3 - "$dir/nbd.sock" "$work/trips.sqlite" "$block" <<'PY'
import os, sys
import nbd

fd = os.open(sys.argv[2], os.O_RDONLY)
block = int(sys.argv[3])
handle = nbd.NBD()
try:
    handle.connect_unix(sys.argv[1])
    length = os.fstat(fd).st_size
    if handle.get_size() != length or not handle.is_read_only():
        raise ValueError("NBD export has unexpected geometry or permissions")
    final_block = (length - 1) // block * block
    for offset, count in ((block - 2048, 4096), (final_block - 2048, 4096), (length - 4096, 4096)):
        if handle.pread(count, offset) != os.pread(fd, count, offset):
            raise ValueError(f"NBD boundary read differs at {offset}")
    handle.shutdown()
finally:
    os.close(fd)
PY
    "$bin/nbdfuse" -r -s "$dir/mount/export" "nbd+unix:///?socket=$dir/nbd.sock" > "$dir/fuse.log" 2>&1 &
    mount_worker=$!
    for i in $(seq 1 50); do
        [[ -r "$dir/mount/export" ]] && break
        kill -0 "$mount_worker"
        sleep .1
    done
    local filesystem integrity fingerprint
    filesystem=$(findmnt -rn -n -T "$dir/mount/export" -o FSTYPE)
    [[ $filesystem == fuse || $filesystem == fuse.* ]]
    integrity=$("$bin/sqlite3" -batch -readonly "file:$dir/mount/export?mode=ro&immutable=1" 'PRAGMA integrity_check;')
    [[ $integrity == ok ]]
    fingerprint=$(sha256sum "$dir/mount/export" | cut -d ' ' -f1)
    [[ $fingerprint == "$expected" ]]
    printf '%s\t%s\t%s\t%s\t%s\n' "$name" "$filesystem" "$integrity" "$fingerprint" ok | tee "$dir/check.tsv"
)

{
    printf 'export\tfilesystem\tintegrity_check\tsha256\tboundary_reads\n'
    check_export raw 65536 -t 1 file "$work/trips.sqlite"
    check_export xz64 65536 -t 1 --filter=xz file "$work/trips.64KiB.sqlite.xz"
    check_export legacy12 65536 -t 1 "$work/aceapex-region.so" "file=$work/ace64.axn"
    for level in 5 6 7 8 11 12; do
        file=ace$level.axn
        [[ $level != 12 ]] || file=ace64.axn
        check_export "ace$level" 65536 -t 1 "$work/ace-prepared.so" "file=$work/$file"
    done
    for level in 3 19; do
        check_export "zstd$level" 65536 -t 1 "$work/zstd-seekable.so" "file=$work/zstd$level.zst"
    done
} > "$work/exports.tsv.part"
mv "$work/exports.tsv.part" "$work/exports.tsv"
cat "$work/exports.tsv"
