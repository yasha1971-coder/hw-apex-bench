#!/usr/bin/env python3
"""Validate compatibility and timing receipts before releasing any measurements."""

import argparse
import json
from pathlib import Path


BACKEND = {"blosc1": "c-blosc", "blosc2": "c-blosc2"}
LIMIT = 0.03


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load(directory, name):
    return json.loads((directory / f"{name}.json").read_text())


def key(row):
    return row["codec"], row["name"], row["forced_block"]


def timing_rows(receipt, reference):
    verified = {key(row): row for row in reference["rows"]}
    result = {}
    require(len(receipt["rows"]) == len(verified), "unexpected number of timing rows")
    for row in receipt["rows"]:
        k = key(row)
        require(k not in result, "duplicate row")
        for field in ("raw", "stored", "bytes_sha256", "input_sha256", "typesize", "memcpyed", "stored_block"):
            require(row[field] == verified[k][field], f"{field} differs for {k}")
        for name in ("encode", "decode"):
            samples = row[f"{name}_s"]
            require(len(samples) == 40 and min(samples) > 0 and row[f"{name}_warmup_s"] >= 0.25,
                    f"timing cell incomplete for {k}")
            require(row[name] == row["raw"] / min(samples) / 1e6, f"rate disagrees for {k}")
        result[k] = row
    return result


def analyze(directory):
    runs, spreads = {}, []
    for backend, expected in BACKEND.items():
        save = load(directory, f"{backend}-save")
        other = "blosc2" if backend == "blosc1" else "blosc1"
        cross = load(directory, f"{other}-cross")
        require(save["library"] == expected and cross["library"] == BACKEND[other], "library differs")
        require(save["rows"] == cross["rows"], "cross decode metadata differs")
        require(all(row["typesize"] in (2, 4, 8) and row["memcpyed"] == 0 for row in save["rows"]),
                "unexpected chunk metadata")
        a, b = (load(directory, f"{backend}-round{n}") for n in (1, 2))
        require(a["library"] == b["library"] == expected and
                a["author_sha256"] == b["author_sha256"] == save["author_sha256"], "environment differs")
        first, second = (timing_rows(receipt, save) for receipt in (a, b))
        require(first.keys() == second.keys(), "A/A rows differ")
        for k, row in first.items():
            for name in ("encode", "decode"):
                x, y = row[name], second[k][name]
                spreads.append(dict(backend=backend, row=k, axis=name, gap=abs(x-y) / ((x+y)/2)))
        runs[backend] = first

    maximum = max(spreads, key=lambda row: row["gap"])
    failures = [row for row in spreads if row["gap"] > LIMIT]
    left, right = (runs[key] for key in ("blosc1", "blosc2"))
    require(len(left) == 8 and len(right) == 9 and left.keys() <= right.keys(), "row grid differs")
    for k in left:
        require(left[k]["input_sha256"] == right[k]["input_sha256"], "the backends saw different inputs")
    if failures:
        return dict(accepted=False, maximum=maximum, failures=failures, spread_count=len(spreads))

    def ratio(codec, name, block=0):
        return right[codec, name, block]["decode"] / left[codec, name, 0]["decode"]

    p1 = ratio("lz4", "uint16 1MiB")
    p2 = ratio("lz4", "float32 1MiB")
    p3 = max(ratio(codec, name, block) for codec, name, block in left)
    p4 = ratio("lz4", "uint16 1MiB", 262144)
    return dict(accepted=True, maximum=maximum, spread_count=len(spreads), spreads=spreads,
                blosc1=list(left.values()), blosc2=list(right.values()),
                forecasts={"P1": [p1, p1 < 1], "P2": [p2, p2 >= .8],
                           "P3": [p3, p3 < 3], "P4": [p4, p4 >= .95]})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipts", type=Path)
    args = parser.parse_args()
    print(json.dumps(analyze(args.receipts), indent=2))


if __name__ == "__main__":
    main()
