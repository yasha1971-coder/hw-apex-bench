#!/usr/bin/env bash
# Build the four codecs under test from the robot's source revisions.
set -euo pipefail

if (( $# != 2 )); then
    echo 'Usage: build-tb.sh TURBOBENCH_TREE WORK' >&2
    exit 2
fi
tree=$(realpath -- "$1")
work=$(realpath -- "$2")
cd "$tree"
[[ $(git rev-parse HEAD) == 70106b90bc7c6ad4932af3979f04edf6b3ab5075 ]]
[[ $(git -C aceapex rev-parse HEAD) == 67135781487416877458ef5bf73f7eb0e5d4205f ]]
for module in lib libbsc misa77 lz4 zlib zstd zxc Turbo-Range-Coder Turbo-Run-Length-Encoding; do
    [[ $(git -C "$module" rev-parse HEAD) == "$(git rev-parse "HEAD:$module")" ]]
    git -C "$module" diff --quiet HEAD
done
git -C aceapex diff --quiet HEAD

# The robot predates fast-p4 and rejects explicit public levels 8 and 9.
# Extend only the accepted level list. The plugin calls and flags stay intact.
python3 - <<'PY'
from pathlib import Path

file = Path("plugin.cc")
code = file.read_bytes()
old = b'"1,2,3,4,11,12,13,14,15,16,17,18,21/t#"'
new = b'"1,2,3,4,8,9,11,12,13,14,15,16,17,18,21/t#"'
if code.count(old) == 1 and new not in code:
    file.write_bytes(code.replace(old, new))
elif code.count(new) != 1 or old in code:
    raise RuntimeError("unexpected ACEAPEX level registry")
PY

# Git creates empty paths for unused gitlinks. TurboBench's makefile uses
# directory existence to enable plugins. Remove only those empty directories.
while IFS=$'\t' read -r object name; do
    if [[ $object == '160000 commit '* && ! -e $name/.git && -d $name ]]; then
        rmdir -- "$name"
    fi
done < <(git ls-tree -r HEAD)

export CC=gcc CXX=g++ LC_ALL=C
if [[ -x $work/tools/usr/bin/nasm ]]; then
    export PATH="$work/tools/usr/bin:$PATH"
fi
{
    date -u
    uname -sr
    sed -n 's/^PRETTY_NAME=//p' /etc/os-release
    gcc -dumpfullversion -dumpversion
    g++ -dumpfullversion -dumpversion
    cmake --version | sed -n '1p'
    make --version | sed -n '1p'
    nasm -v
    for module in . aceapex lib libbsc misa77 lz4 zlib zstd zxc Turbo-Range-Coder Turbo-Run-Length-Encoding; do
        printf '%s\t' "$module"
        git -C "$module" rev-parse HEAD
    done
    printf '%s\n' 'CC=gcc CXX=g++ make STATIC=1 PHAZ=0 RUST=0 CG=gcc'
} >"$work/toolchain.txt"
bash "$HOME/yasha-context/tools/bench-lock" --timeout 7200 --who HW-FAST9-1-build -- \
    make STATIC=1 PHAZ=0 RUST=0 CG=gcc >"$work/build.log" 2>&1
(
    cd "$tree"
    sha256sum turbobench build/aceapex/src/aceapex_api.o build/misa77/libmisa77.a
) >"$work/turbobench.sha256"
