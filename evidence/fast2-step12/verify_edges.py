#!/usr/bin/env python3
"""Check both grouped paths against valid v3 block-end fixtures."""

from itertools import product
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fast2-step9"))
from verify_edges import fixture


def verify(guard_check, sample, work):
    with sample.open("rb") as stream:
        header = stream.read(68)
    raw, archive = work / "fixture.bin", work / "fixture.axf"
    cases = product((0, 1, 15, 16, 17, 63), (5, 32, 33), (0, 15, 31, 32), (8, 9, 10, 11))
    count = 0
    for ll, ml, tail, commands in cases:
        expected, encoded = fixture(header, ll, ml, tail, commands)
        archive.write_bytes(encoded)
        raw.write_bytes(expected)
        subprocess.run([guard_check, archive, raw], check=True)
        count += 1
    print(f"{count} valid fixtures: 2/4-token byte equality with guarded input and output ends; output canary intact")


if __name__ == "__main__":
    verify(*(Path(arg).resolve() for arg in sys.argv[1:]))
