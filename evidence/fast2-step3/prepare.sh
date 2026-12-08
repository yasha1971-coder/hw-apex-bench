#!/usr/bin/env bash
set -euo pipefail

if (( $# != 5 )); then
    echo 'Usage: prepare.sh STEP0_SCRATCH MISA_SOURCE STEP1_SCRATCH SILESIA STEP3_SCRATCH' >&2
    exit 2
fi

here=$(cd -- "$(dirname -- "$0")" && pwd)
prior=$(realpath -- "$1")
misa=$(realpath -- "$2")
step1=$(realpath -- "$3")
source=$(realpath -- "$4")
work=$(realpath -m -- "$5")
mkdir -p -- "$work"
[[ $(git -C "$prior/aceapex" rev-parse HEAD) == 90ebb29ca7f100802cec5ca57e5e2868d6c1aac6 ]]
[[ $(git -C "$misa" rev-parse HEAD) == 8d437fe4222ea83d3cccfd14067d209139ceb679 ]]
[[ -z $(git -C "$prior/aceapex" status --porcelain --untracked-files=no) ]]
[[ -z $(git -C "$misa" status --porcelain --untracked-files=no) ]]

python3 - "$prior/fast2.cpp" "$work/bench.cpp" <<'PY'
from pathlib import Path
import sys

source = Path(sys.argv[1]).read_text()
template = '#include "interleave.h"'
assert source.count(template) == 1
source = source.replace(template, '#include "compact.h"\n#include "benchmark_buffer.h"\n#include <cstring>')
old_buffers = '''    const Bytes archive = load(archive_path);
    Bytes output(misa77::decompressed_buffer_bound(input.size()), 0xff);'''
new_buffers = '''    BenchmarkBuffer archive(fs::file_size(archive_path));
    BenchmarkBuffer output(misa77::decompressed_buffer_bound(input.size()));
    std::ifstream stream(archive_path, std::ios::binary);
    if (!stream.read(reinterpret_cast<char*>(archive.data()), archive.size())) throw std::runtime_error("archive read");
    memset(output.data(), 0xff, output.size());
    if (const char* page_log = getenv("FAST2_PAGE_LOG")) {
        std::ofstream log(page_log, std::ios::app);
        log << variant << '\\t' << archive.size() << '\\t' << archive.huge_bytes()
            << '\\t' << output.size() << '\\t' << output.huge_bytes() << '\\n';
    }
    auto check_output = [&] {
        if (memcmp(input.data(), output.data(), input.size()) != 0) throw std::runtime_error("reconstruction mismatch");
    };'''
assert source.count(old_buffers) == 1
source = source.replace(old_buffers, new_buffers)
measure_start = source.index('void measure(')
source = source[:measure_start] + source[measure_start:].replace('verify(input, output);', 'check_output();')
begin = source.index('        else if (variant == "k1")')
end = source.index('        else throw std::runtime_error("unknown decoder");', begin)
source = source[:begin] + '''        else if (variant == "compact") valid = compact_decode(archive.data(), archive.size(), output.data(), length);
''' + source[end:]
anchor = '    run();\n    check_output();\n    PerfGate gate;'
assert source.count(anchor) == 1
source = source.replace(anchor, '''    if (seconds <= 0) {
        for (size_t i = 0; i < length; ++i) output.data()[i] = ~input[i];
        run();
        check_output();
        std::cout << variant << "\\tbyte-equal\\n";
        return;
    }
    run();
    check_output();
    PerfGate gate;''')
Path(sys.argv[2]).write_text(source)
PY

flags=(-O3 -DNDEBUG -std=c++17 -mavx2 -I"$prior/aceapex/src" -I"$misa/include" -I"$here")
g++ "${flags[@]}" -mbmi2 -c "$here/compact.cpp" -o "$work/compact.o"
g++ "${flags[@]}" "$work/bench.cpp" "$work/compact.o" "$prior/build-ace/libaceapex.a" \
    "$prior/build-misa/libmisa77.a" -lzstd -pthread -o "$work/bench"

fast_archive="$step1/archives/silesia-ace7"
misa_archive="$step1/archives/silesia-misa3"
compact_archive="$work/silesia-compact"
if [[ -s $compact_archive && -s $work/token-stats.json ]]; then
    {
        printf '%s  %s\n' "$(jq -r .source_sha256 "$work/token-stats.json")" "$source"
        printf '%s  %s\n' "$(jq -r .fast7_sha256 "$work/token-stats.json")" "$fast_archive"
        printf '%s  %s\n' "$(jq -r .misa77_sha256 "$work/token-stats.json")" "$misa_archive"
        printf '%s  %s\n' "$(jq -r .compact_sha256 "$work/token-stats.json")" "$compact_archive"
    } | sha256sum -c --status
else
    PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$prior" python3 "$here/transcode.py" \
        "$source" "$fast_archive" "$misa_archive" "$compact_archive" >"$work/token-stats.json"
fi

{
    "$work/bench" measure "$source" "$fast_archive" stock 0
    "$work/bench" measure "$source" "$compact_archive" compact 0
    "$work/bench" measure "$source" "$misa_archive" misa 0
} >"$work/roundtrip.tsv"

(
    cd -- "$work"
    sha256sum bench bench.cpp compact.o silesia-compact >build.sha256
)
