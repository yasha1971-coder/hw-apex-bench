#!/usr/bin/env python3
"""Validate the six TurboBench rows and calculate MB/s from stored times."""

import csv
import json
from pathlib import Path
import sys

POINTS = (("aceapex", "9"), ("aceapex", "8"), ("misa77", "3"), ("misa77", "5"), ("zstd", "3"), ("lz4", "1"))


def summarize(path):
    with path.open(newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    actual = {(row["codec"], row["level"]): row for row in rows}
    if len(rows) != len(POINTS) or set(actual) != set(POINTS):
        raise ValueError(f"unexpected TurboBench rows: {list(actual)}")
    results = {}
    for codec, level in POINTS:
        row = actual[codec, level]
        original, stored = int(row["size"]), int(row["csize"])
        compress, decompress = float(row["ctime"]), float(row["dtime"])
        if row["dataset"] != "silesia.tar" or row["err"].strip() or original != 211_947_520 or min(compress, decompress, stored) <= 0:
            raise ValueError(f"invalid TurboBench result: {row}")
        results[f"{codec} {level}"] = {"stored": stored, "ratio_percent": 100 * stored / original,
                                      "c_mbps": original / compress / 1e6, "d_mbps": original / decompress / 1e6}
    if results["aceapex 9"]["stored"] != 90_023_179:
        raise ValueError("TurboBench fast 9 archive size differs from the round-trip control")
    results["fast9_vs_misa3_d"] = results["aceapex 9"]["d_mbps"] / results["misa77 3"]["d_mbps"]
    return results


if __name__ == "__main__":
    print(json.dumps(summarize(Path(sys.argv[1])), indent=2))
