#!/usr/bin/env bash
set -euo pipefail
src=$(cd -- "$(dirname -- "$0")" && pwd)
work=$(realpath -m "${1:?usage: build.sh WORK ACE_SOURCE ZSTD_SOURCE STEP1_WORK [STEP1_SOURCE]}")
ace=$(realpath "${2:?}")
zstd=$(realpath "${3:?}")
step1=$(realpath "${4:?}")
step1_src=$(realpath "${5:-$src/../nbd1-step1}")
[[ $(git -C "$ace" rev-parse HEAD) == 862714fcb6a2b8ad4ff7a9d8c239771c914bc8d7 ]]
[[ $(git -C "$zstd" rev-parse HEAD) == f8745da6ff1ad1e7bab384bd1f9d742439278e99 ]]
git -C "$ace" diff --quiet HEAD
git -C "$zstd" diff --quiet HEAD
mkdir -p "$work/gen"
s="$zstd/contrib/seekable_format"
includes=(-I"$ace/src" -I"$step1_src" -I"$step1/toolchain/usr/include")
zflags=(-DXXH_NAMESPACE=ZSTD_ -I"$s" -I"$zstd/lib" -I"$zstd/lib/common")
cc -O3 -Wall -Wextra -Werror "${includes[@]}" -c "$src/pack-ace.c" -o "$work/pack-ace.o"
g++ "$work/pack-ace.o" "$step1/ace-build/libaceapex.a" -lzstd -pthread -o "$work/pack-ace"
cc -O3 -Wall -Wextra -Werror "${zflags[@]}" "$src/pack-zstd.c" "$s/zstdseek_compress.c" \
    "$zstd/lib/libzstd.a" -pthread -o "$work/pack-zstd"
python3 "$src/instrument.py" "$ace/src" "$work/gen"
cc -O3 -fPIC -Wall -Wextra -Werror "${includes[@]}" -c "$src/plugin.c" -o "$work/plugin-ace.o"
g++ -O3 -DNDEBUG -fPIC -I"$work/gen" -I"$ace/src" -c "$src/ace-reader.cpp" -o "$work/ace-reader.o"
g++ -shared "$work/plugin-ace.o" "$work/ace-reader.o" -lzstd -pthread \
    -Wl,--wrap=malloc,--wrap=calloc,--wrap=free -o "$work/ace-prepared.so"
cc -O3 -fPIC -shared -Wall -Wextra -Werror -DSEEKABLE "${includes[@]}" "${zflags[@]}" \
    "$src/plugin.c" "$s/zstdseek_decompress.c" "$zstd/lib/libzstd.a" \
    -Wl,--exclude-libs,ALL -pthread -o "$work/zstd-seekable.so"
{
    git -C "$ace" rev-parse HEAD
    git -C "$zstd" rev-parse HEAD
    nbdkit --version
    pkg-config --modversion libzstd
    gcc --version | sed -n '1p'
    (cd "$work"; sha256sum pack-ace pack-zstd ace-prepared.so zstd-seekable.so)
} > "$work/build-info.txt"
