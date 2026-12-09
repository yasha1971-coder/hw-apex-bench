#!/usr/bin/env bash
set -euo pipefail

here=$(cd -- "$(dirname -- "$0")" && pwd)
mkdir -p -- "${1:?usage: bash build.sh WORK_DIRECTORY}"
work=$(cd -- "$1" && pwd)
bin=$work/bin
prefix=$work/install
mkdir -p "$bin" "$work/src"
cd "$work/src"
jobs=${BUILD_JOBS:-3}

fetch() {
    local dest=$1 repo=$2 commit=$3
    if [[ ! -d "$dest/.git" ]]; then
        git init -q "$dest"
        git -C "$dest" remote add origin "https://github.com/$repo.git"
    fi
    if [[ $(git -C "$dest" rev-parse --verify HEAD 2>/dev/null || :) != "$commit" ]]; then
        git -C "$dest" fetch -q --depth=1 origin "$commit"
        git -C "$dest" checkout -q --detach FETCH_HEAD
    fi
    [[ $(git -C "$dest" rev-parse HEAD) == "$commit" ]]
}

download() {
    local name=$1 url=$2 hash=$3
    if [[ ! -f "$name" ]]; then
        curl -fLsS --retry 3 "$url" -o "$name.part"
        mv "$name.part" "$name"
    fi
    printf '%s  %s\n' "$hash" "$name" | shasum -a 256 -c -
}

build() {
    local name=$1 source=$2
    shift 2
    cmake -S "$source" -B "$work/build-$name" -DCMAKE_BUILD_TYPE=Release "$@"
    cmake --build "$work/build-$name" --parallel "$jobs"
}

fetch zstd facebook/zstd f8745da6ff1ad1e7bab384bd1f9d742439278e99
fetch aceapex yasha1971-coder/aceapex 90ebb29ca7f100802cec5ca57e5e2868d6c1aac6
fetch xz tukaani-project/xz a522a226545730551f7e7c2685fab27cf567746c
fetch panvram yasha1971-coder/panvram 83a32a9b6a7fb375fa992404f59da77d9b868940
fetch encoder yasha1971-coder/aceapex d68995137cd26689b266964828a7cd79a1588293

download htslib-1.22.1.tar.bz2 https://github.com/samtools/htslib/releases/download/1.22.1/htslib-1.22.1.tar.bz2 \
    3dfa6eeb71db719907fe3ef7c72cb2ec9965b20b58036547c858c89b58c342f7
[[ -d htslib-1.22.1 ]] || tar -xf htslib-1.22.1.tar.bz2
hts=$PWD/htslib-1.22.1
case "$(uname -s):$(uname -m)" in
    Linux:x86_64) rg_target=x86_64-unknown-linux-musl; rg_hash=1c9297be4a084eea7ecaedf93eb03d058d6faae29bbc57ecdaf5063921491599 ;;
    Linux:aarch64) rg_target=aarch64-unknown-linux-gnu; rg_hash=2b661c6ef508e902f388e9098d9c4c5aca72c87b55922d94abdba830b4dc885e ;;
    Darwin:arm64) rg_target=aarch64-apple-darwin; rg_hash=378e973289176ca0c6054054ee7f631a065874a352bf43f0fa60ef079b6ba715 ;;
    *) printf 'Unsupported runner\n' >&2; exit 2 ;;
esac
rg_release=ripgrep-15.1.0-$rg_target
download "$rg_release.tar.gz" "https://github.com/BurntSushi/ripgrep/releases/download/15.1.0/$rg_release.tar.gz" "$rg_hash"
tar -xf "$rg_release.tar.gz"
cp "$rg_release/rg" "$bin/rg"

build zstd zstd/build/cmake -DCMAKE_INSTALL_PREFIX="$prefix" -DCMAKE_INSTALL_LIBDIR=lib \
    -DZSTD_BUILD_SHARED=OFF -DZSTD_BUILD_STATIC=ON -DZSTD_BUILD_TESTS=OFF -DZSTD_BUILD_CONTRIB=OFF
cmake --install "$work/build-zstd"
cp "$prefix/bin/zstd" "$bin/zstd"

build ace aceapex -DCMAKE_PREFIX_PATH="$prefix" -DACEAPEX_BWT=OFF
cp "$work/build-ace/aceapex" "$bin/aceapex"
build xz xz -DBUILD_TESTING=OFF -DBUILD_SHARED_LIBS=OFF -DCMAKE_INSTALL_PREFIX="$work/xz-install"
cmake --install "$work/build-xz"
cp "$work/xz-install/bin/xz" "$bin/xz"

(
    cd "$hts"
    ./configure --disable-libcurl --disable-bz2 --disable-lzma --without-libdeflate
    make -j "$jobs" bgzip libhts.a
    cp bgzip "$bin/bgzip"
)

python3 -m venv "$work/venv"
"$work/venv/bin/pip" install --disable-pip-version-check --require-hashes --only-binary=:all: --no-deps -r "$here/rapidgzip.txt"
ln -sf "$work/venv/bin/rapidgzip" "$bin/rapidgzip"

cc -O3 -DXXH_NAMESPACE=ZSTD_ -I"$prefix/include" -I"$PWD/zstd/lib/common" -I"$PWD/zstd/contrib/seekable_format" \
    -c zstd/contrib/seekable_format/zstdseek_decompress.c -o "$work/seek-decode.o"
cc -O3 -DXXH_NAMESPACE=ZSTD_ -I"$prefix/include" -I"$PWD/zstd/lib/common" -I"$PWD/zstd/contrib/seekable_format" \
    -c zstd/contrib/seekable_format/zstdseek_compress.c -o "$work/seek-encode.o"
cc -O3 -Iaceapex/c -I"$prefix/include" \
    -Daceapex_decompress=resident_decompress -Daceapex_decompress_ex=resident_decompress_ex \
    -Daceapex_decompress_region=resident_decompress_region -Daceapex_decompress_ranges=resident_decompress_ranges \
    -c aceapex/c/aceapex_decode.c -o "$work/ace-region.o"
bash "$here/build-region.sh" "$work"
if [[ ${COMPRESSED_ACCESS_REGION:-false} == true ]]; then
    fetch aceapex-interactive yasha1971-coder/aceapex ce6b6740c7aae8a01720d615ae024c181b7d52b6
    build ace-interactive aceapex-interactive -DCMAKE_PREFIX_PATH="$prefix"
    cp "$work/build-ace-interactive/aceapex" "$bin/aceapex-interactive"
    bash "$here/build-rapid-counter.sh" "$work"
fi
if [[ ${COMPRESSED_ACCESS_FM:-false} == true ]]; then
    bash "$here/build-fm.sh" "$work"
fi
c++ -O3 -std=c++17 -Ipanvram/csrc -Ipanvram/tools/psearch -I"$prefix/include" "$here/search_session.cpp" \
    "$prefix/lib/libzstd.a" -lz -pthread -o "$bin/search-session"
c++ -O3 -std=c++17 -Iaceapex/src -Iencoder/research/refrel -I"$prefix/include" \
    encoder/research/refrel/refrel3v1.cpp "$work/build-ace/libaceapex.a" "$prefix/lib/libzstd.a" \
    -lz -pthread -o "$bin/refrel3v1"

if [[ ${COMPRESSED_ACCESS_PARALLEL:-false} == true ]]; then
    fetch bsc IlyaGrebnov/libbsc 4d823bc57ca1ae6d39a74b244646ee545ff0dcea
    fetch kanzi flanglet/kanzi-cpp d9066c662c17031233c482404930d772f209080a
    make -C zstd/contrib/pzstd -j "$jobs" pzstd
    cp zstd/contrib/pzstd/pzstd "$bin/pzstd"

    if [[ $(uname -s) == Darwin ]]; then
        brew list --versions libomp >/dev/null || brew install libomp
        omp_prefix=$(brew --prefix libomp)
        omp=(-DOpenMP_C_FLAGS="-Xpreprocessor -fopenmp -I$omp_prefix/include"
            -DOpenMP_C_LIB_NAMES=omp
            -DOpenMP_CXX_FLAGS="-Xpreprocessor -fopenmp -I$omp_prefix/include"
            -DOpenMP_CXX_LIB_NAMES=omp "-DOpenMP_omp_LIBRARY=$omp_prefix/lib/libomp.dylib")
    else
        omp=(-DCMAKE_C_COMPILER=gcc -DCMAKE_CXX_COMPILER=g++)
    fi
    build bsc bsc -DBSC_ENABLE_OPENMP=ON "${omp[@]}"
    cp "$work/build-bsc/bsc" "$bin/bsc"
    if [[ $(uname -s) == Darwin ]]; then
        otool -L "$bin/bsc" | grep libomp
    else
        ldd "$bin/bsc" | grep -E 'libgomp|libomp'
    fi
    cmake -S kanzi -B "$work/build-kanzi" -DCMAKE_BUILD_TYPE=Release
    cmake --build "$work/build-kanzi" --parallel "$jobs" --target kanzi_static
    cp "$work/build-kanzi/kanzi_static" "$bin/knz"

    c++ -O3 -std=c++17 -Iaceapex/src -I"$prefix/include" "$here/audit.cpp" "$here/worker_tracking.cpp" \
        "$prefix/lib/libzstd.a" -pthread -o "$bin/audit"
fi
