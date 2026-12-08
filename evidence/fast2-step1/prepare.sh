#!/usr/bin/env bash
set -euo pipefail

if (( $# != 3 )); then
    echo 'Usage: prepare.sh STEP0_SCRATCH STEP1_SCRATCH SILESIA' >&2
    exit 2
fi

prior=$(realpath -- "$1")
work=$(realpath -m -- "$2")
source_file=$(realpath -- "$3")
binary="$prior/fast2-perf"
mkdir -p -- "$work/archives"

printf '%s  %s\n' a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2 "$source_file" | sha256sum -c --status
printf '%s  %s\n' 56970c8c582e22a168a62d06f229cc97a72eb7507d959e2227b5447dcb936138 "$binary" | sha256sum -c --status

archives=(silesia-ace{4,5,6,7,8} silesia-misa{3,5,6})
for archive in silesia-ace{4,7,8} silesia-misa{3,5,6}; do
    hash=$(awk -v name="$archive" '$2 == name {print $1}' "$prior/archives.sha256")
    printf '%s  %s\n' "$hash" "$prior/archives/$archive" | sha256sum -c --status
    if [[ ! -e $work/archives/$archive ]]; then
        ln -s -- "$prior/archives/$archive" "$work/archives/$archive"
    fi
    [[ $(realpath -- "$work/archives/$archive") == "$prior/archives/$archive" ]]
done

for level in 5 6; do
    archive="$work/archives/silesia-ace$level"
    if [[ ! -s $archive ]]; then
        nice -n 15 taskset -c 2 "$binary" prepare "$source_file" "$archive.tmp" ace "$level" | tee -a "$work/prepare.tsv"
        mv -- "$archive.tmp" "$archive"
    fi
done

(
    cd -- "$work/archives"
    sha256sum -- "${archives[@]}" >"$work/archives.sha256"
    for archive in "${archives[@]}"; do
        printf '%s\t%s\n' "$archive" "$(stat -Lc %s -- "$archive")"
    done >"$work/archive-sizes.tsv"
)
