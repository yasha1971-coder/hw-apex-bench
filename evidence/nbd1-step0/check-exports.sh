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
    local name=$1
    shift
    local dir server mount_worker
    dir=$(mktemp -d "$work/export-checks/$name.XXXXXX")
    mkdir "$dir/mount"
    nbdkit -f -r -U "$dir/nbd.sock" "$@" > "$dir/nbdkit.log" 2>&1 &
    server=$!
    cleanup() {
        if mountpoint -q "$dir/mount"; then fusermount3 -u "$dir/mount"; fi
        kill "$server" 2>/dev/null || true
        wait "$server" 2>/dev/null || true
    }
    trap cleanup EXIT
    for i in $(seq 1 50); do
        [[ -S "$dir/nbd.sock" ]] && break
        kill -0 "$server"
        sleep .1
    done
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
    printf '%s\t%s\t%s\t%s\n' "$name" "$filesystem" "$integrity" "$fingerprint" | tee "$dir/check.tsv"
)

{
    printf 'export\tfilesystem\tintegrity_check\tsha256\n'
    check_export raw file "$work/trips.sqlite"
    check_export xz1m --filter=xz file "$work/trips.1MiB.sqlite.xz"
    check_export xz64 --filter=xz file "$work/trips.64KiB.sqlite.xz"
} > "$work/exports.tsv"
cat "$work/exports.tsv"
