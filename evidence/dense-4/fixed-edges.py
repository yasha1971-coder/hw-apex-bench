#!/usr/bin/env python3
"""Run the published Fixed2 fixtures through the new decoder entry point."""

from pathlib import Path
import sys


source, output = map(Path, sys.argv[1:])
text = source.read_text()
if text.count('#include "fixed.h"') != 1 or text.count('dense3::decode(') < 4:
    raise ValueError('unexpected Fixed2 fixture source')
output.write_text(text.replace('#include "fixed.h"', '#include "fixed_port.h"')
                  .replace('dense3::decode(', 'dense4::fixed_decode('))
