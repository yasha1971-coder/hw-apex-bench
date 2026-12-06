#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C GIT_TERMINAL_PROMPT=0
work=$(realpath -m "${1:?usage: build.sh WORK}")
mkdir -p "$work"

checkout() {
    local path=$1 remote=$2 commit=$3
    if [[ ! -d "$path/.git" ]]; then
        git init -q "$path"
        git -C "$path" fetch -q --depth=1 "$remote" "$commit"
        git -C "$path" checkout -q --detach FETCH_HEAD
    fi
    [[ $(git -C "$path" rev-parse HEAD) == "$commit" ]]
}

bench="$work/lzbench"
ace="$work/aceapex"
misa="$work/misa77"
checkout "$bench" https://github.com/inikep/lzbench.git 5506d5c8420b65042f3ccb7edc895b4329fb9bb4
checkout "$ace" https://github.com/yasha1971-coder/aceapex.git 862714fcb6a2b8ad4ff7a9d8c239771c914bc8d7
checkout "$misa" https://github.com/welcome-to-the-sunny-side/misa77.git 8d437fe4222ea83d3cccfd14067d209139ceb679
git -C "$ace" diff --quiet HEAD
git -C "$misa" diff --quiet HEAD

vendor="$bench/lz+entropy/aceapex"
for file in "$ace"/src/*.h "$ace"/src/{aceapex_api.cpp,aceapex_main.cpp,lit_fse.cpp}; do
    cp -- "$file" "$vendor/"
    cmp -- "$file" "$vendor/${file##*/}"
done

# Source copied from the dev commit is byte-identical. Only the registration and
# the old adapter's level offset change in the lzbench harness.
python3 - "$bench" <<'PY'
from pathlib import Path
import re
import sys

bench = Path(sys.argv[1])
adapter = bench / "lz+entropy/aceapex/aceapex_lzbench.cpp"
source = adapter.read_text()
old = "return lzbench_aceapex_init(insize, level + 10, threads);"
new = "return lzbench_aceapex_init(insize, level, threads);"
assert source.count(old) + source.count(new) == 1
source = source.replace("levels 1..8 = aceapex_compress levels 11..18", "API levels 1..8")
adapter.write_text(source.replace(old, new))
registry = bench / "bench/lzbench.h"
source = registry.read_text()
source, changed = re.subn(r'("aceapex_fast",\s*)"aceapex [^"]+ fast"', r'\1"aceapex dev 862714f fast"', source)
assert changed == 1
source = re.sub(
    r'("aceapex",\s*)"aceapex [^"]+"(,\s*"LZ77 \+ FSE/Huffman",\s*)1,\s*4,',
    r'\1"aceapex dev 862714f"\2 11, 14,', source,
)
registry.write_text(source)
PY

# Assert that every vendored misa77 source/header used by the build is the tag's source.
while IFS= read -r path; do
    local_path=${path#lz+entropy/misa77/}
    cmp -- "$bench/$path" "$misa/$local_path"
done < <(git -C "$bench" ls-files 'lz+entropy/misa77/include/*' 'lz+entropy/misa77/src/*')

make -C "$bench" -j2 CC=gcc CXX=g++ 'BUILD_ONLY=ACEAPEX MISA77 ZSTD LZ4 ZXC' > "$work/build.log" 2>&1 || {
    tail -n 35 "$work/build.log" >&2
    exit 1
}
"$bench/lzbench" -l > "$work/codecs.txt"
"$bench/lzbench" -V > "$work/lzbench-version.txt"
{
    date -u
    uname -r
    gcc --version | head -n 1
    g++ --version | head -n 1
    lscpu | awk -F: '/^Model name:/{print $2}'
    for source in "$bench" "$ace" "$misa"; do printf '%s %s\n' "${source##*/}" "$(git -C "$source" rev-parse HEAD)"; done
    (cd "$work"; sha256sum lzbench/lzbench)
} > "$work/identity.txt"
cat "$work/identity.txt"
