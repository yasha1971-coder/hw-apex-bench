#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
work=$(cd "$1" && pwd)
output=${2:-$work/bin}
mkdir -p "$output"
output=$(cd "$output" && pwd)
hts=$work/src/htslib-1.22.1
zstd=$work/src/zstd
prefix=$work/install
objects=$(mktemp -d)
trap 'rm -f -- "$objects/zstd.c" "$objects/zstd.o" "$objects/bgzf.o" "$objects/ace.c" "$objects/ace.o"; rmdir -- "$objects"' EXIT

python3 - "$zstd/lib/decompress/zstd_decompress.c" "$objects/zstd.c" <<'PY'
from pathlib import Path
import sys
source = Path(sys.argv[1]).read_text()
line = 'dctx->decodedSize += rSize;'
if source.count(line) != 1:
    raise SystemExit('zstd decoded-byte counter anchor changed')
Path(sys.argv[2]).write_text('#include <stddef.h>\nextern void cab_zstd_decoded(size_t);\n'
                            + source.replace(line, line + '\n            cab_zstd_decoded(rSize);'))
PY
cc -O3 -DZSTD_LEGACY_SUPPORT=0 -DXXH_NAMESPACE=ZSTD_ -I"$zstd/lib/decompress" \
    -c "$objects/zstd.c" -o "$objects/zstd.o"
cc -O3 -Dinflate=cab_region_inflate -I"$hts" -c "$hts/bgzf.c" -o "$objects/bgzf.o"
ace=$work/src/aceapex/c
python3 - "$ace/aceapex_decode.c" "$objects/ace.c" <<'PY'
from pathlib import Path
import sys
source = Path(sys.argv[1]).read_text()
line = 'size_t n=cur_csize(c,i);\n    if(c->kind==0)'
if source.count(line) != 1:
    raise SystemExit('ACEAPEX chunk counter anchor changed')
Path(sys.argv[2]).write_text('#include <stddef.h>\nextern void cab_ace_chunk(size_t);\n'
                            + source.replace(line, 'size_t n=cur_csize(c,i);\n    cab_ace_chunk(n);\n    if(c->kind==0)'))
PY
cc -O3 -I"$ace" -I"$prefix/include" \
    -Daceapex_decompress=resident_decompress -Daceapex_decompress_ex=resident_decompress_ex \
    -Daceapex_decompress_region=resident_decompress_region -Daceapex_decompress_ranges=resident_decompress_ranges \
    -c "$objects/ace.c" -o "$objects/ace.o"
for mode in time count; do
    region_objects=("$work/seek-decode.o" "$work/ace-region.o")
    if [[ $mode == count ]]; then
        region_objects=("$work/seek-decode.o" "$objects/ace.o" "$objects/zstd.o" "$objects/bgzf.o")
    fi
    c++ -O3 -std=c++17 -I"$hts" -I"$prefix/include" -I"$zstd/contrib/seekable_format" "$here/region.cpp" \
        "${region_objects[@]}" "$prefix/lib/libzstd.a" "$hts/libhts.a" \
        -lz -pthread -o "$output/region-$mode"
done
c++ -O3 -std=c++17 -I"$work/src/aceapex/src" -I"$hts" -I"$prefix/include" \
    -I"$zstd/contrib/seekable_format" "$here/access.cpp" "$work/ace-region.o" "$work/build-ace/libaceapex.a" \
    "$work/seek-decode.o" "$work/seek-encode.o" "$prefix/lib/libzstd.a" "$hts/libhts.a" -lz -pthread \
    -o "$output/access"
