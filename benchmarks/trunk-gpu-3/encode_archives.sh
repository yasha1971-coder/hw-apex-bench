#!/usr/bin/env bash
# Use the exact same recipe for the two real inputs and the free fixture.
set -euo pipefail
ace=$1
input=$2
prefix=$3
[[ -x $ace && -s $input ]]
clean_env=(env -i "PATH=$PATH" LC_ALL=C)
encode() {
  local name=$1
  shift
  "${clean_env[@]}" "$@" --in "$input" --out "$prefix.$name.aet"
}
encode zstd_1m "$ace" c --level 12 --threads 1
encode zstd_64k "$ace" c --level 12 --threads 1 --ra
encode zstd_16k ACEAPEX_BS=16384 LIT_CHUNK=65536 FSE_CHUNK=4096 "$ace" c --level 12 --threads 1
encode open_1m AX_PROFILE=open "$ace" c --level 12 --threads 1
encode open_64k "$ace" c --level 12 --threads 1 --ra-gpu
encode open_16k AX_PROFILE=open ACEAPEX_BS=16384 LIT_CHUNK=65536 FSE_CHUNK=4096 "$ace" c --level 12 --threads 1
