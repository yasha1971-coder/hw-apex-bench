#!/usr/bin/env python3
"""Run the compact-format comparison and count only timed decode work."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fast2-step1"))
from runner import LOCK, PERF, aa_delta, boundary, clean, load1, locked, record


POINTS = ("stock", "compact", "misa")
SIZE = {"stock": 88_580_614, "compact": 89_205_586, "misa": 90_280_397}
COUNTERS = "decode-work"
PERF[COUNTERS] = "{cycles:u,instructions:u,branches:u,branch-misses:u}"


def observe(options, stage, point, number, label, counters=""):
    key = {"stage": stage, "point": point, "round": number, "label": label, "counters": counters}
    for row in clean(options.log):
        if all(row[field] == value for field, value in key.items()):
            return
    archive = options.compact if point == "compact" else options.archives / (
        "silesia-misa3" if point == "misa" else "silesia-ace7")
    while True:
        if load1(boundary(0)) >= 0.30:
            time.sleep(10)
            continue
        command = ["flock", LOCK, sys.executable, str(Path(__file__).resolve()), "locked", str(options.binary),
                   str(options.source), str(archive), point, counters]
        result = json.loads(subprocess.check_output(command, text=True))
        record(options.log, {**key, **result})
        if result["status"] == "ERROR":
            raise RuntimeError(result)
        if result["status"] == "CLEAN":
            if not result["equal"] or result["seconds"] < 1 or result["original"] != 211_947_520 or result["stored"] != SIZE[point]:
                raise RuntimeError("Timed observation failed the archive arbiter")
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
            pivot = index % len(POINTS)
            order = POINTS[pivot:] + POINTS[:pivot]
            for point in (order[::-1] if index % 2 else order):
                observe(options, "speed", point, index + 1, point)
    if options.mode in ("perf", "all"):
        for point in POINTS:
            observe(options, "perf", point, 1, COUNTERS, COUNTERS)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "locked":
        binary, source, archive, point, counters = sys.argv[2:]
        print(json.dumps(locked(binary, source, archive, 0, point, counters, 1)))
    else:
        parser = argparse.ArgumentParser()
        parser.add_argument("mode", choices=("aa", "speed", "perf", "all"))
        for name in ("binary", "source", "archives", "compact", "log"):
            parser.add_argument(name, type=Path)
        main(parser.parse_args())
