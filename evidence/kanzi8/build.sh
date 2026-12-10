#!/usr/bin/env bash
set -euo pipefail

work=$(realpath -- "$1")
base=$(realpath -- "$2")
tree="$work/tb"
cd "$tree"
[[ $(git rev-parse HEAD) == 70106b90bc7c6ad4932af3979f04edf6b3ab5075 ]]
[[ $(git -C aceapex rev-parse HEAD) == e90ed4e759de3465823060d889f435ae2d39d145 ]]
[[ $(git -C kanzi-cpp rev-parse HEAD) == 1330414143be82209e0a0860d2b9f8ab567c94b5 ]]
[[ $(git -C "$work/r66" rev-parse HEAD) == 24b8eceedd8fc0c17f4c43c9ade97a742d7be6f3 ]]
git -C aceapex diff --quiet HEAD
git -C kanzi-cpp diff --quiet HEAD
git -C "$work/r66" diff --quiet HEAD

for module in lib libbsc lz4 zlib zstd zxc Turbo-Range-Coder Turbo-Run-Length-Encoding; do
    if [[ ! -e $module/.git ]]; then
        git clone -q --shared "$base/$module" "$module"
    fi
    [[ $(git -C "$module" rev-parse HEAD) == "$(git rev-parse "HEAD:$module")" ]]
    git -C "$module" diff --quiet HEAD
done
if [[ ! -e Turbo-Range-Coder/libsais/.git ]]; then
    git clone -q --shared "$base/Turbo-Range-Coder/libsais" Turbo-Range-Coder/libsais
fi
[[ $(git -C Turbo-Range-Coder/libsais rev-parse HEAD) == "$(git -C Turbo-Range-Coder rev-parse HEAD:libsais)" ]]
while IFS=$'\t' read -r object name; do
    if [[ $object == '160000 commit '* && ! -e $name/.git && -d $name ]]; then
        rmdir -- "$name"
    fi
done < <(git ls-tree -r HEAD)

python3 - <<'PY'
from pathlib import Path
import re
import subprocess

registry = Path('plugin.cc')
old_levels = b'1,2,3,4,11,12,13,14,15,16,17,18,21/t#'
new_levels = b'1,2,3,4,11,12,13,14,15,16,17,18,21,22/t#'
text = subprocess.check_output(['git', 'show', 'HEAD:plugin.cc'])
if text.count(old_levels) == 1:
    registry.write_bytes(text.replace(old_levels, new_levels))
elif text.count(new_levels) != 1:
    raise SystemExit('unexpected ACEAPEX registry')

makefile = Path('makefile')
text = subprocess.check_output(['git', 'show', 'HEAD:makefile'], text=True)
if '# HW-KANZI8-1 BWT' not in text:
    anchor = 'OB += $(BUILD)/$(ACEAPEX_DIR)/aceapex_api.o\n'
    flags = '-DXXH_INLINE_ALL -Izstd/lib -I$(ACEAPEX_DIR) -c $< -o $@'
    if text.count(anchor) != 1 or text.count(flags) != 1:
        raise SystemExit('unexpected ACEAPEX make rule')
    text = text.replace(flags, '-DAX_BWT -Iaceapex/third_party/libsais/include ' + flags)
    text = text.replace(anchor, anchor + '''# HW-KANZI8-1 BWT: add the product's existing BWT objects.
ACE_BWT := archive_h23 entropy_qf entropy_v3 library_bwt preprocess
OB += $(addprefix $(BUILD)/aceapex/src/bwt/,$(addsuffix .o,$(ACE_BWT)))
OB += $(BUILD)/aceapex/third_party/libsais/src/libsais.o
$(BUILD)/aceapex/src/bwt/%.o: aceapex/src/bwt/%.cpp aceapex-libsais-namespace.h
\t@mkdir -p $(dir $@)
\t$(CXX) -std=c++17 -O2 -march=native -include aceapex-libsais-namespace.h -Iaceapex/third_party/libsais/include -c $< -o $@
$(BUILD)/aceapex/third_party/libsais/src/libsais.o: aceapex/third_party/libsais/src/libsais.c aceapex-libsais-namespace.h
\t@mkdir -p $(dir $@)
\t$(CC) -O3 -march=native -include aceapex-libsais-namespace.h -Iaceapex/third_party/libsais/include -c $< -o $@
''')
    makefile.write_text(text)

# TurboRC and ACEAPEX each ship their own libsais.
declarations = Path('aceapex/third_party/libsais/include/libsais.h').read_text()
symbols = sorted(set(re.findall(r'^\s*LIBSAIS_API\b[^;\n]*\b(libsais\w*)\s*\(', declarations, re.MULTILINE)))
assert {'libsais', 'libsais_bwt_aux', 'libsais_unbwt_aux'}.issubset(symbols)
Path('aceapex-libsais-namespace.h').write_text(''.join(f'#define {symbol} aceapex_bench_{symbol}\n' for symbol in symbols))
PY

export CC=gcc CXX=g++ LC_ALL=C
export PATH="$(dirname -- "$base")/tools/usr/bin:$PATH"
{
    uname -sr
    gcc -dumpfullversion -dumpversion
    g++ -dumpfullversion -dumpversion
    cmake --version | sed -n '1p'
    nasm -v
    for module in . aceapex kanzi-cpp libbsc lib lz4 zlib zstd zxc Turbo-Range-Coder Turbo-Range-Coder/libsais Turbo-Run-Length-Encoding; do
        printf '%s\t' "$module"
        git -C "$module" rev-parse HEAD
    done
    printf 'r66\t'
    git -C "$work/r66" rev-parse HEAD
    printf '%s\n' 'CC=gcc CXX=g++ make STATIC=1 PHAZ=0 RUST=0 CG=gcc'
    printf '%s\n' 'r66: g++ -std=c++17 -O2 -o r66-cli fast/evolve_fast.cpp'
} >"$work/toolchain.txt"
git diff --ignore-space-at-eol -- makefile plugin.cc >"$work/turbobench-build.patch"
bash "$HOME/yasha-context/tools/bench-lock" --timeout 7200 --who HW-KANZI8-1-build -- \
    make STATIC=1 PHAZ=0 RUST=0 CG=gcc >"$work/build.log" 2>&1
g++ -std=c++17 -O2 -o "$work/r66-cli" "$work/r66/fast/evolve_fast.cpp" >"$work/r66-build.log" 2>&1
(cd "$work"; sha256sum tb/turbobench r66-cli) >"$work/binaries.sha256"
