#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
work=$(realpath "$1")
jobs=${CPU_BUILD_JOBS:-2}
mkdir -p "$work/src" "$work/bin"
cd "$work/src"

ace_pin=${ACE_PIN:-e2cb0463c30d6d3dcce7321cc0ac80f779a09b30}
[[ $ace_pin =~ ^[0-9a-f]{40}$ ]]
zstd_pin=916e8e70b33317d469a41ee837e47317807815c8
hts_version=1.22.1
if [[ ! -d aceapex/.git ]]; then
  git init -q aceapex
  git -C aceapex fetch --depth=1 https://github.com/yasha1971-coder/aceapex.git "$ace_pin"
  git -C aceapex checkout --detach FETCH_HEAD
fi
if [[ ! -d zstd/.git ]]; then
  git init -q zstd
  git -C zstd fetch --depth=1 https://github.com/facebook/zstd.git "$zstd_pin"
  git -C zstd checkout --detach FETCH_HEAD
fi
[[ $(git -C aceapex rev-parse HEAD) == "$ace_pin" && -z $(git -C aceapex status --porcelain --untracked-files=no) ]]
[[ $(git -C zstd rev-parse HEAD) == "$zstd_pin" && -z $(git -C zstd status --porcelain --untracked-files=no) ]]
ace=$work/src/aceapex
zstd=$work/src/zstd
if [[ ${HTSLIB_EXISTING:-} ]]; then
  hts=$(realpath "$HTSLIB_EXISTING")
else
  tarfile=htslib-$hts_version.tar.bz2
  curl -fLSs --retry 2 --max-time 120 "https://github.com/samtools/htslib/releases/download/$hts_version/$tarfile" -o "$tarfile"
  printf '%s  %s\n' 3dfa6eeb71db719907fe3ef7c72cb2ec9965b20b58036547c858c89b58c342f7 "$tarfile" | sha256sum -c -
  tar -xf "$tarfile"
  hts=$work/src/htslib-$hts_version
  ( cd "$hts"; ./configure --disable-libcurl --disable-bz2 --disable-lzma --without-libdeflate; make -j "$jobs" bgzip libhts.a )
fi
[[ $("$hts/bgzip" --version | head -1) == *"$hts_version"* ]]

make -C "$ace" -j "$jobs" ZSTD_SRC="$zstd" aceapex
cp "$ace/aceapex" "$work/bin/aceapex"
cp "$hts/bgzip" "$work/bin/bgzip"

# Match reference CLI compiler flags for the CPU ABI, except for CLI entrypoint.
c++ -std=c++17 -O3 -march=native -funroll-loops -DAX_BWT -I"$ace/src" \
  -I"$ace/third_party/libsais/include" -I"$zstd/lib" -c "$ace/src/aceapex_api.cpp" -o "$work/ace-api.o"
# Public persistent-reader C99 path; rename full-decoder exports when linking the C++ ABI alongside it.
cc -O3 -I"$ace/c" -I"$zstd/lib" \
  -Daceapex_decompress=resident_decompress -Daceapex_decompress_ex=resident_decompress_ex \
  -Daceapex_decompress_region=resident_decompress_region -Daceapex_decompress_ranges=resident_decompress_ranges \
  -c "$ace/c/aceapex_decode.c" -o "$work/ace-region.o"
for operation in compress decompress; do
  cc -O3 -DXXH_NAMESPACE=ZSTD_ -I"$zstd/lib" -I"$zstd/lib/common" -I"$zstd/contrib/seekable_format" \
    -c "$zstd/contrib/seekable_format/zstdseek_$operation.c" -o "$work/seek-$operation.o"
done
c++ -std=c++17 -O3 -march=native -I"$ace/src" -I"$hts" -I"$zstd/lib" -I"$zstd/contrib/seekable_format" \
  "$here/cpu_bench.cpp" "$work/ace-api.o" "$work/ace-region.o" "$work/seek-compress.o" "$work/seek-decompress.o" \
  "$ace"/src/bwt/*.o "$ace/third_party/libsais/src/libsais.o" "$ace/build/zstd/libzstd.a" "$hts/libhts.a" \
  -lz -pthread -lm -o "$work/bin/cpu_bench"
ace_version=$(sed -n 's/^#define ACEAPEX_VERSION_STRING "\([0-9.]*\)".*$/\1/p' "$ace/src/aceapex.h")
[[ -n $ace_version ]]
{
  printf 'ACEAPEX %s %s\nZstd 1.6.0 %s\nHTSlib %s\n' "$ace_version" "$ace_pin" "$zstd_pin" "$hts_version"
  cc --version | sed -n '1p'
  c++ --version | sed -n '1p'
  printf '%s\n' 'HTSlib source tar SHA-256 3dfa6eeb71db719907fe3ef7c72cb2ec9965b20b58036547c858c89b58c342f7' \
    'ACE CLI: -std=c++17 -O3 -march=native -funroll-loops -DACEAPEX_CLI -DAX_BWT' \
    'ACE library harness: -std=c++17 -O3 -march=native -funroll-loops -DAX_BWT' \
    'ACE BWT objects -std=c++17 -O2 -march=native; libsais and zstd static objects -O3 -march=native' \
    'ACE persistent C99: -O3, renamed four overlapping full/region exports, no other compile defines' \
    'Zstd seekable contribution: -O3 -DXXH_NAMESPACE=ZSTD_' \
    'Harness link and driver: -std=c++17 -O3 -march=native -lz -pthread -lm, static pinned codec objects'
  ( cd "$hts"; ./config.status --config; grep -E '^(CC|CFLAGS|CPPFLAGS|LDFLAGS)[[:space:]]*=' config.mk )
  sha256sum "$work/bin/aceapex" "$work/bin/cpu_bench" "$work/bin/bgzip" "$ace/build/zstd/libzstd.a" "$hts/libhts.a"
} > "$work/build-passport.txt"
