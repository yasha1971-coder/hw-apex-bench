#!/usr/bin/env python3
"""Use the FAST-2 locked speed loop and counters for the v4 comparison."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fast2-step1"))
from runner import LOCK, PERF, aa_delta, boundary, clean, load1, locked, record

POINTS = ("stock", "fast8-cap", "v4-cap", "optimal-bytes", "v4-bytes", "misa",
          "fast8-both", "optimal-branches", "v4-branches")
COUNTERS = "decode-work"
PERF[COUNTERS] = "{cycles:u,instructions:u,branches:u,branch-misses:u}"


def observe(options, stage, point, number, label, counters=""):
    key = dict(stage=stage, point=point, round=number, label=label, counters=counters)
    if any(all(row[field] == value for field, value in key.items()) for row in clean(options.log)):
        return
    archive = options.archives / f"silesia-{point}"
    if point.startswith("v4-"):
        decoder = "v4"
    else:
        decoder = "misa" if point == "misa" else "stock"
    expected = archive.stat().st_size
    while True:
        if load1(boundary(0)) >= 0.30:
            time.sleep(10)
            continue
        command = ["flock", LOCK, sys.executable, __file__, "locked", *map(str, (options.binary, options.source,
                   archive, decoder, counters))]
        result = json.loads(subprocess.check_output(command, text=True))
        record(options.log, key | result)
        if result["status"] == "ERROR":
            raise RuntimeError(result)
        if result["status"] == "CLEAN":
            if not result["equal"] or result["seconds"] < 1 or result["original"] != 211_947_520 or result["stored"] != expected:
                raise RuntimeError("timed observation failed the archive arbiter")
            print(stage, number, point, label, f'{result["mbps"]:.2f}', flush=True)
            return
        time.sleep(10)


def main(options):
    if options.mode in ("aa", "all"):
        for index in range(5):
            for label in ("AB" if index % 2 == 0 else "BA"):
                observe(options, "aa", "stock", index + 1, label)
    a, b, delta = aa_delta(options.log)
    print(f"A/A {a:.3f} / {b:.3f}, delta {delta:.4%}", flush=True)
    if delta > 0.02:
        raise RuntimeError("A/A exceeded 2%")
    if options.mode in ("speed", "all"):
        for index in range(5):
            order = POINTS[index:] + POINTS[:index]
            for point in (order[::-1] if index % 2 else order):
                observe(options, "speed", point, index + 1, point)
    if options.mode in ("perf", "all"):
        for point in POINTS:
            observe(options, "perf", point, 1, COUNTERS, COUNTERS)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "locked":
        binary, source, archive, decoder, counters = sys.argv[2:]
        print(json.dumps(locked(binary, source, archive, 0, decoder, counters, 1)))
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("mode", choices=("aa", "speed", "perf", "all"))
        for name in ("binary", "source", "archives", "log"):
            parser.add_argument(name, type=lambda value: Path(value).resolve())
        main(parser.parse_args())
