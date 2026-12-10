#!/usr/bin/env python3
"""Replay the explicit decoder's dispatch on an already verified archive."""

from collections import Counter
import json
from pathlib import Path
import struct
import sys


def trace(data):
    if data[:8] != b'DENSE4E\n':
        raise ValueError('expected explicit-offset archive')
    size, window, frames = struct.unpack_from('<QII', data, 8)
    table = struct.unpack_from('<255H', data, 24) + (0,)
    read_word = struct.Struct('<I').unpack_from
    read_shape = struct.Struct('<H').unpack_from
    position = 534
    counters = Counter()
    total = 0
    for _ in range(frames):
        frame, nc, ne, nl = struct.unpack_from('<IIII', data, position)
        command = position + 16
        command_end = command + nc
        extension = command_end
        extension_end = extension + ne
        literals = output = 0
        while command < command_end:
            groups = min((command_end - command) // 16, (frame - output) // 192, (nl - literals) // 64)
            stop = command + 16 * groups
            limit = min(window, output)
            reason = 'guarded_tail'
            remaining = 4
            while command < stop:
                token, = read_word(data, command)
                entry = table[token & 255]
                length = (entry >> 4) & 127
                if not 4 <= length <= 32:
                    reason = 'non_direct_shape'
                    break
                if (token >> 8) + 32 > limit:
                    reason = 'conservative_history_bound'
                    break
                ll = entry & 15
                literals += ll
                output += ll + length
                counters['direct'] += 1
                command += 4
                remaining -= 1
                if not remaining:
                    counters['completed_quartets'] += 1
                    remaining = 4
            if command == command_end:
                break
            code = data[command]
            entry = table[code]
            command += 4
            if code == 255:
                entry, = read_shape(data, extension)
                extension += 2
                counters['escapes'] += 1
            literals += entry & 15
            output += (entry & 15) + ((entry >> 4) & 127)
            counters[reason] += 1
            counters['checked'] += 1
        if extension != extension_end or literals != nl or output != frame:
            raise ValueError('path count disagrees with the frame header')
        position = extension_end + nl + 16
        total += frame
    if position != len(data) or total != size:
        raise ValueError('path count disagrees with the archive header')
    return counters


if __name__ == '__main__':
    print(json.dumps(trace(Path(sys.argv[1]).read_bytes()), sort_keys=True))
