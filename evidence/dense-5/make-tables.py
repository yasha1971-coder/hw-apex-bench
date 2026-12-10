#!/usr/bin/env python3
"""Generate C++ data initializers from the pinned Heavy codebook tuples."""

from csv import DictReader
from pathlib import Path
import sys


source, output = map(Path, sys.argv[1:])
books = {'a': [], 's': []}
with source.open(newline='') as stream:
    for row in DictReader(stream):
        values = books[row['book']]
        if int(row['command']) != len(values) or row['kind'] not in 'LRSNF':
            raise ValueError('codebook order or kind')
        literals, match = (int(row[key]) for key in ('literals', 'length'))
        if not (0 <= literals <= 32768 and 0 <= match <= 65536):
            raise ValueError('codebook length')
        values.append(f"    entry('{row['kind']}', {literals}, {match}),")
if any(len(values) != 256 for values in books.values()):
    raise ValueError('codebook size')
output.write_text('/* Heavy tuple data under LICENSE.misa77. */\n' + ''.join(
    f'inline constexpr std::array<Entry, 256> book_{name} = {{\n' + '\n'.join(values) + '\n};\n'
    for name, values in books.items()))
