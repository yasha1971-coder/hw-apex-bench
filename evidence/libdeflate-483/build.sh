#!/usr/bin/env bash
set -euo pipefail
work=$(cd "$1" && pwd)
cc=/usr/bin/gcc
common=(-O2 -DNDEBUG -std=gnu11)
mkdir -p "$work/src" "$work/bin" "$work/build"
for spec in 'historical libdeflate-1.26 zlib-turbo-historical' 'current libdeflate-1.27 zlib-turbo-1.2.3'; do
    read -r name ld zt <<< "$spec"
    for source in "$ld" "$zt"; do
        mkdir "$work/src/$source"
        tar -xzf "$work/$source.tar.gz" -C "$work/src/$source" --strip-components=1
    done
    ldsrc="$work/src/$ld"
    ztsrc="$work/src/$zt"
    build="$work/build/$name"
    mkdir "$build"
    cmake -S "$ldsrc" -B "$build/ld" \
        -DCMAKE_C_COMPILER="$cc" -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_C_FLAGS=-std=gnu11 '-DCMAKE_C_FLAGS_RELEASE=-O2 -DNDEBUG' \
        -DLIBDEFLATE_BUILD_SHARED_LIB=OFF -DLIBDEFLATE_BUILD_STATIC_LIB=ON \
        -DLIBDEFLATE_BUILD_GZIP=OFF -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
    cmake --build "$build/ld" --parallel 1
    mkdir "$build/zt"
    for unit in adler32 compress crc32 deflate infback inffast inflate inftrees trees uncompr zutil; do
        "$cc" "${common[@]}" -I"$ztsrc" -c "$ztsrc/$unit.c" -o "$build/zt/$unit.o"
    done
    ar rcs "$build/zt/libz.a" "$build/zt/"*.o
    "$cc" "${common[@]}" -Wall -Wextra -DHAVE_OPENSSL_ABI -I"$ldsrc" -I"$ztsrc" \
        "$work/deflate_bench.c" "$build/ld/libdeflate.a" "$build/zt/libz.a" \
        -Wl,-l:libcrypto.so.3 -pthread -o "$work/bin/$name"
done
"$cc" --version
sha256sum "$work/bin/historical" "$work/bin/current" \
    "$work/build/historical/ld/libdeflate.a" "$work/build/historical/zt/libz.a" \
    "$work/build/current/ld/libdeflate.a" "$work/build/current/zt/libz.a"
