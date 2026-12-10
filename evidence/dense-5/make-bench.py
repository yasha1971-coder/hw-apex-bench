#!/usr/bin/env python3
"""Bind the original paired harness to the independent Heavy decoder."""

from pathlib import Path
import subprocess
import sys


base, adapter, output = map(Path, sys.argv[1:])
subprocess.run([sys.executable, str(adapter), str(base), str(output), 'heavy.h'], check=True)
source = output.read_text()
start = source.index('    const bool dense = codec == "dense";')
end = source.index('        if (!equal)', start)
source = source[:start] + '''    const auto decode = [&] {
        const bool equal = codec == "heavy"
            ? heavy_probe::decode(archive.data(), archive.size(), output.data(), raw.size())
            : misa77::decompress(archive.data(), archive.size(), output.data(), output.size()) == raw.size();
''' + source[end:]
source = source.replace('#include "decoder.h"', '#include "heavy.h"')
source = source.replace('(codec == "table" || codec == "dense" || codec == "misa")',
                        '(codec == "heavy" || codec == "misa")')
output.write_text(source)
