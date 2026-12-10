#!/usr/bin/env python3
"""Reuse the frozen dense-1 parser and change the costs of its transitions."""

import sys
from pathlib import Path


def change(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f'unexpected dense-1 source: {old}')
    return source.replace(old, new)


base, generated = map(Path, sys.argv[1:])
parser, marker, _ = base.read_text().partition('struct Encoded {')
if not marker:
    raise ValueError('unexpected encoder boundary')
parser = change(parser, '1 + penalty + (repeats ? 0 : width(distance))',
                '2 + penalty + (repeats ? 0 : width(distance) - 1)')
parser = change(parser, 'cost[i] + scale + scale / 15', 'cost[i] + scale + 2 * scale / 15')
generated.write_text(parser + '} // namespace\n')
