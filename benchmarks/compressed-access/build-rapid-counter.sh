#!/usr/bin/env bash
set -euo pipefail
work=$(cd "$1" && pwd)
python=$work/venv/bin/python
dir=$work/rapid-counter-source
mkdir -p "$dir"
cd "$dir"
curl -fLsS --retry 3 'https://files.pythonhosted.org/packages/09/6a/e39793694c8cc26c014d482bc50e85e18c8fc08a6b8d7c4fa3d809bd43a8/rapidgzip-0.16.2.tar.gz' -o rapidgzip.tar.gz
printf '%s  %s\n' 6b16c1db72f97b548b36eb61c95aa2c0099a318609d41c1abc2110393d2dc505 rapidgzip.tar.gz | shasum -a 256 -c -
tar -xf rapidgzip.tar.gz
cd rapidgzip-0.16.2
"$python" - <<'PY'
from pathlib import Path
path = Path('src/rapidgzip/GzipChunkFetcher.hpp')
source = path.read_text()
marker = 'return GzipChunk<ChunkData>::decodeChunk('
end = 'decodedSize, cancelThreads, chunkDataConfiguration, untilOffsetIsExact );'
if source.count(marker) != 1 or source.count(end) != 1:
    raise SystemExit('rapidgzip decoded-byte counter anchors changed')
source = '#include <atomic>\n#include <cstddef>\ninline std::atomic<std::size_t> cab_decoded_total{0};\n' + source
source = source.replace(marker, marker.replace('return ', 'auto decoded = ')).replace(
    end, end + '\n        cab_decoded_total.fetch_add(decoded.decodedSizeInBytes, std::memory_order_relaxed);'
               '\n        return decoded;')
path.write_text(source)
path = Path('rapidgzip.pyx')
with path.open('a') as file:
    file.write('''\n
cdef extern from "rapidgzip/GzipChunkFetcher.hpp":
    """
    static size_t cab_total() { return cab_decoded_total.load(std::memory_order_relaxed); }
    """
    size_t cab_total()

def cab_decoded_bytes():
    return cab_total()
''')
PY
"$python" -m pip install --disable-pip-version-check --no-deps --target "$work/rapid-counter" .
PYTHONPATH="$work/rapid-counter" "$python" -c 'import rapidgzip; assert rapidgzip.cab_decoded_bytes() == 0'
