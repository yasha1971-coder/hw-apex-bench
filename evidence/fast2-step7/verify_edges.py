#!/usr/bin/env python3
"""Exercise the literal escape, hot-copy boundary, and structural rejection."""

from itertools import product
from pathlib import Path
import struct
import subprocess
import sys


def fixture(ll, ml, tail):
    seed = bytes(range(64))
    tail_bytes = b"y" * tail
    if not ml:
        commands, extensions, offsets, literals, decoded = b"", b"", b"", tail_bytes, tail_bytes
        hot = 0
    else:
        commands = bytes(((7 << 5) | (ml - 1), (min(7, ll) << 5) | (ml - 1)))
        extensions = (64).to_bytes(3, "little") + (ll.to_bytes(3, "little") if ll >= 7 else b"")
        offsets = bytes(6)
        literals = seed + b"x" * ll + tail_bytes
        decoded = seed + seed[:ml] + b"x" * ll + seed[:ml] + tail_bytes
        hot = int(len(decoded) - 64 >= 32) + int(ml + tail >= 32)
    block = (struct.pack("<IIII", len(commands), hot, len(extensions) // 3, len(literals)) + commands +
             extensions + offsets + b"\0" + literals + bytes(32))
    archive = (struct.pack("<8sQIIQ", b"F2V4BLK\0", len(decoded), 1 << 20, 1, 0) +
               struct.pack("<QQ", 0, len(block)) + block)
    return decoded, archive


def verify(bench, work):
    count = 0
    for ll, ml, tail in [*product((0, 6, 7, 31, 32, 33, 64), (4, 32), (0, 1, 31, 32)), (0, 0, 1)]:
        decoded, archive = fixture(ll, ml, tail)
        raw_path = work / "boundary.bin"
        archive_path = work / "boundary.v4"
        raw_path.write_bytes(decoded)
        archive_path.write_bytes(archive)
        cmd = [bench, "measure", raw_path, archive_path, "v4", "0"]
        subprocess.run(cmd, stdout=subprocess.DEVNULL, check=True)
        count += 1

    decoded, archive = fixture(32, 4, 31)
    raw_path.write_bytes(decoded)
    mutations = ((0, 0x80, "v4 archive header"), (52, 0x03, "v4 tail or hot count"),
                 (72, 0x80, "v4 match bounds"), (79, 0x80, "reconstruction mismatch"))
    for index, mask, message in mutations:
        damaged = bytearray(archive)
        damaged[index] ^= mask
        archive_path.write_bytes(damaged)
        result = subprocess.run(cmd, capture_output=True, text=True)
        if not result.returncode or message not in result.stderr:
            raise RuntimeError(f"damage at {index}: expected {message}, got {result.stderr.strip()}")
    archive_path.write_bytes(archive[:-1])
    result = subprocess.run(cmd, capture_output=True, text=True)
    if not result.returncode or "v4 archive coverage" not in result.stderr:
        raise RuntimeError("v4 truncation was not rejected")
    print(f"{count} byte-equal boundary fixtures; five negative controls rejected")


if __name__ == "__main__":
    verify(*map(Path, sys.argv[1:]))
