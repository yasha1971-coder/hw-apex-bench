#!/usr/bin/env python3
"""Count encoded fast 7 commands eligible by length for the new direct copies."""

import json
from pathlib import Path
import struct
import sys


def coverage(data):
    if data[:12] != b"ACEPX2\0\0\x03\0\0\0" or struct.unpack_from("<I", data, 40)[0] != 8:
        raise ValueError("expected a fast 7 v3 archive")
    blocks = struct.unpack_from("<I", data, 24)[0]
    offsets = struct.unpack_from(f"<{blocks + 1}Q", data, 68)
    body = 68 + 8 * (blocks + 1)
    if offsets[0] != 0 or body + offsets[-1] != len(data):
        raise ValueError("invalid block index")
    stats = dict(tokens=0, direct=0, direct_literal16=0, direct_literal17_to_32=0,
                 direct_match32=0, both_short=0)
    for block in range(blocks):
        start, end = body + offsets[block], body + offsets[block + 1]
        n = struct.unpack_from("<I", data, start)[0]
        control_end = start + 12 + 4 * n
        if control_end + 64 > end:
            raise ValueError("invalid token span")
        stats["tokens"] += n
        for word, in struct.iter_unpack("<I", memoryview(data)[start + 12:control_end]):
            literal, match_code = word & 63, (word >> 6) & 63
            if literal == 63 or match_code == 63:
                continue
            stats["direct"] += 1
            stats["direct_literal16"] += literal <= 16
            stats["direct_literal17_to_32"] += 17 <= literal <= 32
            stats["direct_match32"] += match_code + 8 <= 32
            stats["both_short"] += literal <= 32 and match_code + 8 <= 32
    return stats


if __name__ == "__main__":
    print(json.dumps(coverage(Path(sys.argv[1]).read_bytes()), sort_keys=True))
