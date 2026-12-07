#!/usr/bin/env bash
set -euo pipefail
work=$(realpath "${1:?usage: build-readers.sh WORK STEP1_WORK STEP2_WORK ACE_SOURCE ZSTD_SOURCE}")
step1=$(realpath "${2:?}")
step2=$(realpath "${3:?}")
ace=$(realpath "${4:?}")
zstd=$(realpath "${5:?}")
[[ $(git -C "$ace" rev-parse HEAD) == 862714fcb6a2b8ad4ff7a9d8c239771c914bc8d7 ]]
[[ $(git -C "$zstd" rev-parse HEAD) == f8745da6ff1ad1e7bab384bd1f9d742439278e99 ]]
git -C "$ace" diff --quiet HEAD
git -C "$zstd" diff --quiet HEAD
cd "$work"
python3 - "$step2/src/plugin.c" <<'PY'
from pathlib import Path
import sys

source = Path(sys.argv[1]).read_text()
anchor = "    table_ns = now_ns() - start;"
if source.count(anchor) != 1:
    raise SystemExit("the Step 2 ready hook differs")
release = """
    if (madvise((void *)map, map_size, MADV_DONTNEED)) {
        nbdkit_error("cannot release mapped pages after index preparation");
        return -1;
    }"""
Path("cold-plugin.c").write_text(source.replace(anchor, anchor + release))
PY
includes=(-I"$ace/src" -I"$step1/src" -I"$step1/toolchain/usr/include" -I"$step2/src")
flags=(-D_DEFAULT_SOURCE -O3 -fPIC -Wall -Wextra -Werror)
cc "${flags[@]}" "${includes[@]}" -c cold-plugin.c -o cold-ace.o
g++ -shared cold-ace.o "$step2/ace-reader.o" -lzstd -pthread \
    -Wl,--wrap=malloc,--wrap=calloc,--wrap=free -o ace-cold.so
s="$zstd/contrib/seekable_format"
cc "${flags[@]}" "${includes[@]}" -DSEEKABLE -DXXH_NAMESPACE=ZSTD_ -shared \
    -I"$s" -I"$zstd/lib" -I"$zstd/lib/common" cold-plugin.c "$s/zstdseek_decompress.c" \
    "$zstd/lib/libzstd.a" -Wl,--exclude-libs,ALL -pthread -o zstd-cold.so
sha256sum cold-plugin.c ace-cold.so zstd-cold.so > reader-build.sha256
