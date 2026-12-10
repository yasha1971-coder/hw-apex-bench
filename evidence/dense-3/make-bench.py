#!/usr/bin/env python3
"""Reuse the dense-2 paired benchmark envelope with the fixed-wire decoder."""

from pathlib import Path
import subprocess
import sys


base, dense2_adapter, output = map(Path, sys.argv[1:])
subprocess.run([sys.executable, str(dense2_adapter), str(base), str(output), 'fixed.h'], check=True)
source = output.read_text()
changes = {'#include "decoder.h"': '#include "fixed.h"', 'dense2::decode': 'dense3::decode'}
for old, new in changes.items():
    if source.count(old) != 1:
        raise ValueError(f'unexpected paired benchmark: {old}')
    source = source.replace(old, new)
output.write_text(source)
