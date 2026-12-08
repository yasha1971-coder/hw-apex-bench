#!/usr/bin/env python3
"""Compare encoder decisions through the byte-identical stock decoder executable."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fast2-step1"))
from runner import LOCK, PERF, aa_delta, boundary, clean, load1, locked, record


POINTS = ("stock", "cap32", "misa", "merge", "both")
COUNTERS = "decode-work"
PERF[COUNTERS] = "{cycles:u,instructions:u,branches:u,branch-misses:u}"


def observe(options, stage, point, number, label, counters=""):
    key = {"stage": stage, "point": point, "round": number, "label": label, "counters": counters}
    for row in clean(options.log):
        if all(row[field] == value for field, value in key.items()):
            return
    archive = options.archives / f"silesia-{point}"
    decoder = "misa" if point == "misa" else "stock"
    expected = archive.stat().st_size
    while True:
        if load1(boundary(0)) >= 0.30:
            time.sleep(10)
            continue
        command = ["flock", LOCK, sys.executable, str(Path(__file__).resolve()), "locked", str(options.binary),
                   str(options.source), str(archive), decoder, counters]
        result = json.loads(subprocess.check_output(command, text=True))
        record(options.log, {**key, **result})
        if result["status"] == "ERROR":
            raise RuntimeError(result)
        if result["status"] == "CLEAN":
            if not result["equal"] or result["seconds"] < 1 or result["original"] != 211_947_520 or result["stored"] != expected:
                raise RuntimeError("Timed observation failed the archive arbiter")
            print(stage, number, point, label, f'{result["mbps"]:.2f}', flush=True)
            return
        time.sleep(10)


def main(options, points=POINTS):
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
            shift = index % len(points)
            order = points[shift:] + points[:shift]
            for point in (order[::-1] if index % 2 else order):
                observe(options, "speed", point, index + 1, point)
    if options.mode in ("perf", "all"):
        for point in points:
            observe(options, "perf", point, 1, COUNTERS, COUNTERS)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "locked":
        binary, source, archive, decoder, counters = sys.argv[2:]
        print(json.dumps(locked(binary, source, archive, 0, decoder, counters, 1)))
    else:
        parser = argparse.ArgumentParser()
        parser.add_argument("mode", choices=("aa", "speed", "perf", "all"))
        for name in ("binary", "source", "archives", "log"):
            parser.add_argument(name, type=Path)
        parser.add_argument("--points", nargs="+", default=POINTS, help="archive suffixes in the speed/perf sweep")
        options = parser.parse_args()
        main(options, options.points)
