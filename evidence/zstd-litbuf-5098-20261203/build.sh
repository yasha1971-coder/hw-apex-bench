#!/usr/bin/env bash
# build.sh - ZSTD-LITBUF-5098: the decoder builds compared. dev f8ebfae68 with ZSTD_DECODER_INTERNAL_BUFFER = 64 (control: must be
# slower), 4096, 16384, 65536 (dev's default), 131072 (= ZSTD_LBMAX: literals always fit - no split on the current code), a
# byte-identical copy of the 65536 build (A/A), and 0a794f5af (the parent of 6a7ede3df "Reduce size of dctx by reutilizing
# dst buffer (#2751)", the commit that added split literals; 156 decoder commits older than dev). gcc -O2, the decoder sources
# and zd_bench.c in one link; x86 asm (huf_decompress_amd64.S) where the tree has it. Sources come from `git archive` of the
# clone (no build tool of the clone is run). Frames: zd_compress.c linked with dev's lib, levels 1 3 19, content size in header.
# Usage: build.sh <zstd clone> <out dir>
set -euo pipefail
Z=$1; O=$2; mkdir -p "$O/bin" "$O/src" "$O/frames"; H=$(cd "$(dirname "$0")" && pwd)
src() { local c=$1 d="$O/src/$1"; [ -d "$d" ] || { mkdir -p "$d"; git -C "$Z" archive "$c" lib | tar -x -C "$d"; }; echo "$d"; }
mk() {   # mk <name> <commit> <buffer or empty>
  local name=$1 c=$2 buf=$3 d; d=$(src "$c")
  local S; S=$(ls "$d"/lib/common/*.c "$d"/lib/decompress/*.c); [ -f "$d/lib/decompress/huf_decompress_amd64.S" ] && S="$S $d/lib/decompress/huf_decompress_amd64.S"
  gcc -O2 ${buf:+-DZSTD_DECODER_INTERNAL_BUFFER=$buf} -I"$d/lib" -I"$d/lib/common" -o "$O/bin/$name" "$H/zd_bench.c" $S
  echo "$name $c buffer=${buf:-default} $(sha256sum < "$O/bin/$name" | cut -c1-16)"
}
mk lb64     f8ebfae68 64
mk lb4k     f8ebfae68 4096
mk lb16k    f8ebfae68 16384
mk lb64k    f8ebfae68 65536
mk lb128k   f8ebfae68 131072
mk presplit 0a794f5af ""
cp "$O/bin/lb64k" "$O/bin/lb64k_aa"
d=$(src f8ebfae68)
gcc -O2 -I"$d/lib" -I"$d/lib/common" -o "$O/bin/zd_compress" "$H/zd_compress.c" $(ls "$d"/lib/common/*.c "$d"/lib/compress/*.c) -lpthread
for f in "$HOME/golden/mixed/silesia.ref.tar" "$HOME/golden/text/enwik8"; do b=$(basename "$f"); for lv in 1 3 19; do
  [ -s "$O/frames/$b.$lv.zst" ] || "$O/bin/zd_compress" "$f" "$O/frames/$b.$lv.zst" $lv; done; done
ls -la "$O/frames" | awk 'NR>1{print $5, $9}'
