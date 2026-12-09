#!/usr/bin/env bash
set -euo pipefail

if (( $# != 2 )); then
    echo 'Usage: prepare.sh PINNED_CROWN3_BUILD_RECIPE WORK_DIRECTORY' >&2
    exit 2
fi
recipe=$(realpath "$1")
work=$(realpath -m "$2")
mkdir -p "$work"
printf 'bbbe7227ae53d7d9225a886f0d6b8ac794717735d84831efc8d0729b7d8eea80  %s\n' "$recipe" | sha256sum -c --status
[[ $(grep -Fc 'BUILD_ONLY=ACEAPEX MISA77 ZSTD LZ4 ZXC' "$recipe") == 1 ]]
sed 's/BUILD_ONLY=ACEAPEX MISA77 ZSTD LZ4 ZXC/BUILD_ONLY=ACEAPEX MISA77 ZSTD LZ4 BROTLI XZ BSC ZLIB KANZI/' "$recipe" >"$work/build.sh"
bash "$work/build.sh" "$work"
