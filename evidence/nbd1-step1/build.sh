#!/usr/bin/env bash
set -euo pipefail
source_dir=$(cd -- "$(dirname -- "$0")" && pwd)
work=$(realpath -m "${1:?usage: build.sh WORK ACEAPEX_SOURCE}")
ace=$(realpath -- "${2:?usage: build.sh WORK ACEAPEX_SOURCE}")
pin=862714fcb6a2b8ad4ff7a9d8c239771c914bc8d7
[[ $(git -C "$ace" rev-parse HEAD) == "$pin" ]]
git -C "$ace" diff --quiet HEAD
mkdir -p "$work/debs" "$work/toolchain"
(
  cd "$work/debs"
  apt-get download nbdkit-plugin-dev=1.24.1-2ubuntu4
  for package in nbdkit-plugin-dev_*.deb; do dpkg-deb -x "$package" "$work/toolchain"; done
)
cmake -S "$ace" -B "$work/ace-build" -DCMAKE_BUILD_TYPE=Release -DACEAPEX_BUILD_CLI=OFF -DCMAKE_POSITION_INDEPENDENT_CODE=ON
cmake --build "$work/ace-build" --target aceapex --parallel 2
flags=(-O3 -std=c11 -Wall -Wextra -Werror -fPIC -I"$ace/src" -I"$work/toolchain/usr/include")
cc "${flags[@]}" -c "$source_dir/pack.c" -o "$work/pack.o"
cc "${flags[@]}" -c "$source_dir/plugin.c" -o "$work/plugin.o"
read -r -a zstd_flags <<< "$(pkg-config --libs libzstd)"
g++ "$work/pack.o" "$work/ace-build/libaceapex.a" "${zstd_flags[@]}" -pthread -o "$work/axn-pack"
g++ -shared "$work/plugin.o" "$work/ace-build/libaceapex.a" "${zstd_flags[@]}" -pthread -o "$work/aceapex-region.so"
nbdkit "$work/aceapex-region.so" --dump-plugin > "$work/plugin-info.txt"
{
  printf 'aceapex %s\n' "$pin"
  nbdkit --version
  printf 'libzstd %s\n' "$(pkg-config --modversion libzstd)"
  gcc --version | sed -n '1p'
  g++ --version | sed -n '1p'
  (cd "$work"; sha256sum axn-pack aceapex-region.so)
} > "$work/build-info.txt"
