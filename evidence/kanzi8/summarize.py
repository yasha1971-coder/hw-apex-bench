#!/usr/bin/env python3
"""Read unrounded TB timings and enforce the preregistered Kanzi A/A gate."""

import csv
import json
from pathlib import Path
import statistics
import sys

SIZE = 211_947_520


def read(runs, key, expected):
    path = runs / (runs / f"{key}.selected").read_text().strip()
    if (path / "status.txt").read_text().strip() != "CLEAN":
        raise ValueError(f"non-CLEAN run: {path}")
    result = {}
    with (path / "silesia.tar.tbb").open(newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            point = f"{row['codec']} {row['level']}"
            archive = int(row["csize"])
            seconds = float(row["dtime"])
            if (point in result or row["dataset"] != "silesia.tar" or row["err"].strip()
                    or int(row["size"]) != SIZE or min(archive, seconds) <= 0):
                raise ValueError(f"invalid result for {key}: {row}")
            result[point] = {"bytes": archive, "seconds": seconds, "param": row["param"],
                             "receipt": path.relative_to(runs).as_posix()}
    if result.keys() != set(expected):
        raise ValueError(f"wrong result rows for {key}: {result.keys()}")
    if "bsc 0" in result and result["bsc 0"]["param"] != "e0":
        raise ValueError(f"wrong bsc options for {key}: {result['bsc 0']}")
    return result


def aa(runs, mode, number):
    a, b = (read(runs, f"{mode}-aa{number}{side}", ["kanzi 8"])["kanzi 8"] for side in "ab")
    if a["bytes"] != b["bytes"]:
        raise ValueError(f"non-reproducible Kanzi archive size: {a}, {b}")
    gap = abs(a["seconds"] / b["seconds"] - 1)
    return a, b, gap


def summarize(runs):
    output = {}
    for mode in ("whole", "pieces"):
        accepted = int((runs / f"{mode}-aa.accepted").read_text())
        a, b, gap = aa(runs, mode, accepted)
        if gap > 0.01:
            raise ValueError(f"A/A > 1%: {mode}, {gap:.4%}")
        rows = {"kanzi 8": {**a, "seconds": statistics.median((a["seconds"], b["seconds"])),
                           "receipt": [a["receipt"], b["receipt"]]}}
        rows.update(read(runs, f"{mode}-peers", ["kanzi 9", "bsc 0"]))
        rows.update(read(runs, f"{mode}-bwt", ["aceapex 22"]))
        rows.update(read(runs, f"{mode}-cm", ["aceapex 21"]))
        for data in rows.values():
            data.update(ratio=100 * data["bytes"] / SIZE, mbps=SIZE / data["seconds"] / 1e6,
                        vs8=rows["kanzi 8"]["seconds"] / data["seconds"],
                        vs9=rows["kanzi 9"]["seconds"] / data["seconds"])
        output[mode] = {"aa_percent": 100 * gap, "aa_pair": accepted, "rows": rows}
    return output


if __name__ == "__main__":
    if sys.argv[1] == "aa":
        _, _, runs, mode, number = sys.argv
        _, _, gap = aa(Path(runs), mode, number)
        print(f"{mode} A/A {number}: {gap:.4%}")
        sys.exit(0 if gap <= 0.01 else 5)
    print(json.dumps(summarize(Path(sys.argv[1])), indent=2))
