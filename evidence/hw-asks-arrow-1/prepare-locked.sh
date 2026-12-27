#!/usr/bin/env bash
set -euo pipefail
root=$(pwd -P)
source=${1:?usage: prepare-locked.sh INPUT.parquet}
expected=c4d59da7bbc8abaeeeb1727947ee93d9891a71acb42854bd80db1571b2030510
mkdir -p "$root/receipts"
exec 9>/run/lock/ovh-bench.lock
flock -x 9
{
    date -u --iso-8601=ns
    cat /proc/loadavg
    nproc
    printf '%s  %s\n' "$expected" "$source" | sha256sum -c -
    test "$(stat -c %s "$source")" = 49961641
    test ! -e "$root/data"
    "$root/target/release/arrow-zstd-pages" prepare "$source" "$root/data"
    sha256sum "$root/data/"*.parquet
    stat -c '%s %n' "$root/data/"*.parquet
    sha256sum "$root/target/release/arrow-zstd-pages" "$root/Cargo.lock"
    date -u --iso-8601=ns
    cat /proc/loadavg
} > "$root/receipts/prepare.log" 2>&1
