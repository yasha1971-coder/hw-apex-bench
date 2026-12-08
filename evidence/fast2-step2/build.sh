#!/usr/bin/env bash
set -euo pipefail

if (( $# != 4 )); then
    echo 'Usage: build.sh STEP0_SCRATCH MISA_SOURCE STEP1_SCRATCH STEP2_SCRATCH' >&2
    exit 2
fi

here=$(cd -- "$(dirname -- "$0")" && pwd)
prior=$(realpath -- "$1")
misa=$(realpath -- "$2")
step1=$(realpath -- "$3")
work=$(realpath -m -- "$4")
mkdir -p -- "$work"

[[ $(git -C "$prior/aceapex" rev-parse HEAD) == 90ebb29ca7f100802cec5ca57e5e2868d6c1aac6 ]]
[[ $(git -C "$misa" rev-parse HEAD) == 8d437fe4222ea83d3cccfd14067d209139ceb679 ]]
[[ -z $(git -C "$prior/aceapex" status --porcelain --untracked-files=no) ]]
[[ -z $(git -C "$misa" status --porcelain --untracked-files=no) ]]
source_flags=$(awk -F: '/^flags/{print " " $2 " "; exit}' /proc/cpuinfo)
for feature in avx2 avx512bw bmi2; do [[ "$source_flags" == *" $feature "* ]]; done

python3 - "$prior/fast2.cpp" "$work/bench.cpp" <<'PY'
from pathlib import Path
import sys

source = Path(sys.argv[1]).read_text()
source = source.replace('#include "interleave.h"', '#include "fast7_variants.h"\n#include <cstring>')
begin = source.index('        else if (variant == "k1")')
end = source.index('        else throw std::runtime_error("unknown decoder");', begin)
cases = {"control": "control", "masked": "masked", "prefetch": "prefetch", "both": "both"}
branches = [f'        else if (variant == "{label}") valid = fast7_{function}(archive.data(), archive.size(), output.data(), length);'
            for label, function in cases.items()]
source = source[:begin] + '\n'.join(branches) + '\n' + source[end:]
anchor = '    run();\n    verify(input, output);\n    PerfGate gate;'
assert source.count(anchor) == 1
source = source.replace(anchor, '''    if (seconds <= 0) {
        for (size_t i = 0; i < length; ++i) output[i] = ~input[i];
        run();
        verify(input, output);
        std::cout << variant << "\\tbyte-equal\\n";
        return;
    }
    run();
    verify(input, output);
    PerfGate gate;''')
Path(sys.argv[2]).write_text(source)
PY

flags=(-O3 -DNDEBUG -std=c++17 -mavx2 -I"$prior/aceapex/src" -I"$misa/include" -I"$here")
g++ "${flags[@]}" -DFAST7_MASKED=0 -c "$here/fast7_variants.cpp" -o "$work/avx2.o"
g++ "${flags[@]}" -mavx512bw -mbmi2 -mprefer-vector-width=256 -DFAST7_MASKED=1 \
    -c "$here/fast7_variants.cpp" -o "$work/masked.o"
g++ "${flags[@]}" "$work/bench.cpp" "$work/avx2.o" "$work/masked.o" \
    "$prior/build-ace/libaceapex.a" "$prior/build-misa/libmisa77.a" -lzstd -pthread -o "$work/bench"

(
    cd -- "$step1/archives"
    awk '$2=="silesia-ace7" || $2=="silesia-misa3"' "$step1/archives.sha256" > "$work/archives.sha256"
    [[ $(wc -l < "$work/archives.sha256") -eq 2 ]]
    sha256sum -c --status "$work/archives.sha256"
)
(
    cd -- "$work"
    sha256sum bench bench.cpp avx2.o masked.o >build.sha256
)
