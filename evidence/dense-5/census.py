#!/usr/bin/env python3
"""Count Heavy wire commands and direct-path shapes without timing the decoder."""

from collections import Counter
from csv import DictReader
import json
from pathlib import Path
import sys


def main(tables, path):
    data = path.read_bytes()
    if len(data) < 8 or data[7] not in (1, 5):
        raise ValueError('expected Heavy A or S')
    output = int.from_bytes(data[:7], 'little')
    book = 'a' if data[7] == 1 else 's'
    with tables.open(newline='') as stream:
        table = [(row['kind'], int(row['literals']), int(row['length']))
                 for row in DictReader(stream) if row['book'] == book]
    if len(table) != 256:
        raise ValueError('missing codebook')
    if output <= 32:
        raise ValueError('expected framed archive')
    kinds, total = Counter(), Counter()
    widths = {'L': 0, 'R': 0, 'S': 1, 'N': 2, 'F': 3}
    position = 8
    while position < len(data):
        if len(data) - position < 9:
            raise ValueError('truncated block header')
        commands, offsets, literals = (int.from_bytes(data[i:i + 3], 'little')
                                       for i in range(position, position + 9, 3))
        position += 9
        stop = position + commands + offsets + literals
        if stop > len(data):
            raise ValueError('truncated block')
        offsets_used, literals_used, match_output = 0, 0, 0
        for code, count in Counter(data[position:position + commands]).items():
            kind, ll, ml = table[code]
            kinds[kind] += count
            offsets_used += count * widths[kind]
            literals_used += count * ll
            match_output += count * ml
            total['short_shape'] += count * (ll <= 16 and 1 <= ml <= 32)
            total['short_distance_1byte_shape'] += count * (kind == 'S' and ll <= 16 and 1 <= ml <= 32)
        if offsets_used != offsets or literals_used > literals:
            raise ValueError('stream size mismatch')
        total['blocks'] += 1
        total['commands'] += commands
        total['offset_bytes'] += offsets
        total['literal_bytes'] += literals
        total['trailing_literals'] += literals - literals_used
        total['match_bytes'] += match_output
        position = stop
    if total['literal_bytes'] + total['match_bytes'] != output:
        raise ValueError('decoded size mismatch')
    print(json.dumps(dict(total, book=book, kinds=kinds, original=output, stored=len(data)), indent=2))


if __name__ == '__main__':
    main(*(Path(argument) for argument in sys.argv[1:]))
