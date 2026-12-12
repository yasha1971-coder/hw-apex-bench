#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C
script=$(cd "$(dirname "$0")" && pwd)
work=$1
mode=$2
evidence=$work/evidence
mkdir -p "$evidence"
cd "$work"
tb=9dea46e149a5d2f6481ab18475b718e7236aace5
ace=372c6f584d2971863e31089dba07535fd944bd42
corpus=a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2
case $(uname -m) in aarch64|arm64) ;; *) exit 2 ;; esac
pin=(env)
make_args=(PHAZ=0 RUST=0)
case $(uname -s) in
    Darwin)
        export HOMEBREW_NO_AUTO_UPDATE=1
        for package in nasm libomp llvm openssl@3; do
            brew list --versions "$package" || brew install "$package"
        done
        export PATH="$(brew --prefix llvm)/bin:$PATH" CC=clang CXX=clang++
        sysctl -n machdep.cpu.brand_string >"$evidence/cpu.txt"
        ;;
    Linux)
        if ! command -v nasm >/dev/null; then sudo apt-get update && sudo apt-get install -y nasm; fi
        export CC=gcc CXX=g++
        core=$(python3 -c 'import os; print(min(os.sched_getaffinity(0)))')
        pin=(taskset -c "$core")
        make_args+=(STATIC=1)
        lscpu >"$evidence/cpu.txt"
        ;;
    *) exit 2 ;;
esac

git init -q tb
git -C tb fetch -q --depth=1 https://github.com/powturbo/TurboBench.git "$tb"
git -C tb checkout -q --detach FETCH_HEAD
cd tb
[[ $(git rev-parse HEAD) == "$tb" ]]
git submodule update --init --depth 1 -- lib libbsc misa77 lz4 zlib zstd zxc Turbo-Range-Coder Turbo-Run-Length-Encoding
git -C Turbo-Range-Coder submodule update --init --depth 1 -- libsais
git init -q aceapex
git -C aceapex fetch -q --depth=1 https://github.com/yasha1971-coder/aceapex.git "$ace"
git -C aceapex checkout -q --detach FETCH_HEAD
[[ $(git -C aceapex rev-parse HEAD) == "$ace" ]]
while IFS=$'\t' read -r object name; do
    if [[ $object == '160000 commit '* && ! -e $name/.git && -d $name ]]; then
        rmdir -- "$name"
    fi
done < <(git ls-tree -r HEAD)
python3 - <<'PY'
from pathlib import Path
import platform

p = Path('plugin.cc')
d = p.read_bytes()
old = b'"1,2,3,4,11,12,13,14,15,16,17,18,21/t#"'
assert d.count(old) == 1
p.write_bytes(d.replace(old, b'"1,2,3,4,9,11,12,13,14,15,16,17,18,21/t#"'))

if platform.system() == 'Darwin':
    p = Path('turbobench.c')
    d = p.read_bytes()
    line = b'#define _GNU_SOURCE'
    assert d.count(line) == 1
    p.write_bytes(d.replace(line, b'#define _DARWIN_C_SOURCE\n' + line))
PY
git diff -- plugin.cc turbobench.c >"$evidence/registry.patch"
{
    date -u
    uname -a
    printf 'Image %s %s\n' "${ImageOS:-}" "${ImageVersion:-}"
    git rev-parse HEAD
    git submodule status --recursive
    git -C aceapex rev-parse HEAD
    "$CC" --version
    "$CXX" --version
} >"$evidence/build-provenance.txt"
make -j2 -C Turbo-Range-Coder BUILD="$PWD/build/Turbo-Range-Coder" DEFS=-D_NQUANT
make -j2 "${make_args[@]}" CG="$CC"
shasum -a 256 turbobench >>"$evidence/build-provenance.txt"
"$CXX" -O2 -std=c++17 -Iaceapex/src "$script/profile_check.cpp" \
    build/aceapex/src/aceapex_api.o build/zstd/libzstd.a -pthread -o "$work/profile-check"
"$work/profile-check" >"$evidence/profile-check.txt"
cd "$work"

curl -fsSL --retry 3 --max-time 240 \
    https://raw.githubusercontent.com/DataCompression/corpus-collection/0aa6db9f65ba775bbd04a980a371db48dcb291da/Silesia-Corpus/silesia.tar.gz \
    | gzip -dc > silesia.tar
printf '%s  silesia.tar\n' "$corpus" | shasum -a 256 -c

if [[ $mode == profile ]]; then
    cd "$work/tb"
    "$CXX" -O2 -g -no-pie -std=c++17 -Iaceapex/src -Imisa77/include "$script/decode_profile.cpp" \
        build/aceapex/src/aceapex_api.o build/misa77/libmisa77.a build/zstd/libzstd.a -pthread -o "$work/decode-profile"
    nm -n -C "$work/decode-profile" >"$evidence/profile-symbols.txt"
    "${pin[@]}" "$work/decode-profile" "$work/silesia.tar" >"$evidence/profile.tsv"
    exit 0
fi
[[ $mode == compare ]]
head -c 2097152 silesia.tar >smoke-input.tar

run_case() (
    output="$evidence/$1"
    mkdir "$output"
    cd "$output"
    ln -s "$work/$2" silesia.tar
    ln -s "$work/tb/turbobench.ini" turbobench.ini
    command=("${pin[@]}" "$work/tb/turbobench" silesia.tar -U -i1,3 -V0 -C3 "-e$3")
    printf '%q ' "${command[@]}" >command.txt
    printf '\n' >>command.txt
    OMP_NUM_THREADS=1 "${command[@]}" >stdout.txt 2>stderr.txt
    rm -- silesia.tar turbobench.ini
)

run_case smoke smoke-input.tar 'aceapex,1,3,9/misa77,3,5,6'
python3 "$script/report.py" "$evidence" --smoke
run_case grid silesia.tar 'aceapex,1,3,9/misa77,3,5,6'
run_case aa silesia.tar 'misa77,3/aceapex,9'
python3 "$script/report.py" "$evidence" >"$evidence/comparison.json"
