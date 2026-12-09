#!/usr/bin/env python3
"""Generate the deterministic intact-input corpus."""

import argparse
import hashlib
import json
from pathlib import Path
import struct


SEED = 80801
COUNT = 1000
SIZE = 16384


def block(number):
    coordinate = struct.pack("<II", SEED, number)
    period = (33, 127, 511, 8191)[number % 4]
    pattern = hashlib.shake_256(coordinate).digest(period)
    tail = (pattern * ((SIZE + period - 1) // period))[:SIZE - len(coordinate)]
    return coordinate + tail


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("output", type=Path)
args = parser.parse_args()
digest = hashlib.sha256()
with args.output.open("wb") as output:
    for case in range(COUNT):
        data = block(case)
        output.write(data)
        digest.update(data)
print(json.dumps(dict(seed=SEED, cases=COUNT, bytes_per_case=SIZE, sha256=digest.hexdigest())))
