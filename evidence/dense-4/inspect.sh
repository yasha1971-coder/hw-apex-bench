#!/usr/bin/env bash
set -euo pipefail

binary=$1
shift
for name in "$@"; do
    symbol=$(nm --defined-only "$binary" | awk -v name="$name" '!found && $3 ~ name && $2 ~ /[TtW]/ { print $3; found=1 }')
    if [[ -z $symbol ]]; then
        printf 'Missing decoder symbol: %s\n' "$name" >&2
        exit 1
    fi
    objdump -d -Mintel --disassemble="$symbol" "$binary" | c++filt | sed 's/[[:space:]]*$//' >"$name.asm"
    grep -Eq '^[[:space:]]+[[:xdigit:]]+:' "$name.asm"
done
