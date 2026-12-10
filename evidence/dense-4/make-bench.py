#!/usr/bin/env python3
"""Extend the established paired harness with the dense-4 entry points."""

from pathlib import Path
import subprocess
import sys


base, adapter, output = map(Path, sys.argv[1:4])
phase = sys.argv[4]
if phase not in ('explicit', 'fixed'):
    raise ValueError(phase)
subprocess.run([sys.executable, str(adapter), str(base), str(output), 'decoder.h'], check=True)
source = output.read_text()
header = '#include "explicit.h"\n#include "wide_copy.h"'
if phase == 'fixed':
    header += '\n#include "fixed_port.h"'
codecs = {'explicit': 'dense4::explicit_decode', 'fast9': 'wide_copy_decode', 'fixed-stock': 'dense3::decode'}
if phase == 'fixed':
    codecs['fixed'] = 'dense4::fixed_decode'
start = source.index('    const bool dense = codec == "dense";')
end = source.index('        if (!equal)', start)
branch = '    const auto decode = [&] {\n        const bool equal =\n'
for name, decoder in codecs.items():
    branch += f'            codec == "{name}" ? {decoder}(archive.data(), archive.size(), output.data(), raw.size()) :\n'
branch += '            misa77::decompress(archive.data(), archive.size(), output.data(), output.size()) == raw.size();\n'
source = source[:start] + branch + source[end:]
condition = '(' + ' || '.join(f'codec == "{name}"' for name in (*codecs, 'misa')) + ')'
source = source.replace('#include "decoder.h"', header)
source = source.replace('(codec == "table" || codec == "dense" || codec == "misa")', condition)
output.write_text(source)
