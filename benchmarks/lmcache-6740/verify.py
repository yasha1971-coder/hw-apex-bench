#!/usr/bin/env python3
"""Verify the anonymized shared-KV serving replay from the L4 run."""

import argparse
import csv
from pathlib import Path


ARMS = ("raw-a", "framed-a", "framed-b", "raw-b")
PREFIXES = tuple(f"{index:05d}" for index in range(128))
COLUMNS = (
    "arm",
    "prefix",
    "host_l1_hits",
    "filesystem_l2_hits",
    "cuda_retrieved_blocks",
    "host_l1_sha256_matches",
    "first_token_id",
)


def verify(path):
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream, delimiter="\t")
        if tuple(next(reader, ())) != COLUMNS:
            raise ValueError("unexpected log header")
        observed = {}
        for line, row in enumerate(reader, 2):
            if len(row) != len(COLUMNS):
                raise ValueError(f"line {line}: wrong column count")
            arm, prefix, *measurements = row
            key = arm, prefix
            if arm not in ARMS or prefix not in PREFIXES or key in observed:
                raise ValueError(f"line {line}: unexpected or repeated arm/prefix")
            if any(not value.isascii() or not value.isdecimal() for value in measurements):
                raise ValueError(f"line {line}: expected unsigned integers")
            l1, l2, retrieved, sha_matches, token = map(int, measurements)
            if l1 != 0 or l2 != 2 or retrieved == 0 or sha_matches != 2:
                raise ValueError(f"{arm}/{prefix}: restore evidence failed")
            observed[key] = token
    expected = {(arm, prefix) for arm in ARMS for prefix in PREFIXES}
    if observed.keys() != expected:
        raise ValueError(f"missing {len(expected - observed.keys())} arm/prefix rows")
    for arm in ARMS[1:]:
        for prefix in PREFIXES:
            if observed[arm, prefix] != observed["raw-a", prefix]:
                raise ValueError(f"{arm}/{prefix}: first token differs from raw-a")
    for arm in ARMS:
        print(f"{arm}: 128/128 L2 hits with CUDA retrieval, 256/256 host KV SHA matches")
    print("First token: 128/128 agree across all four arms")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", nargs="?", type=Path, default=Path(__file__).with_name("replay.tsv"))
    args = parser.parse_args()
    try:
        verify(args.log)
    except (OSError, ValueError) as error:
        parser.exit(1, f"FAIL: {error}\n")


if __name__ == "__main__":
    main()
