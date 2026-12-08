#!/usr/bin/env python3
"""Compare fast 7 changes with unchanged archive bytes and the same-run referee."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fast2-step1"))
from runner import LOCK, aa_delta, boundary, clean, load1, locked, record


POINTS = ("stock", "masked", "misa", "prefetch", "control", "both")
GROUPS = ("level1-same-window", "backend-detail")
FAST7_BYTES = 88_580_614
MISA3_BYTES = 90_280_397


def observe(options, stage, variant, round_number, label, counters=""):
    key = {"stage": stage, "point": variant, "round": round_number, "label": label, "counters": counters}
    for row in clean(options.log):
        if all(row[field] == value for field, value in key.items()):
            return
    is_misa = variant == "misa"
    archive = options.archives / ("silesia-misa3" if is_misa else "silesia-ace7")
    expected = MISA3_BYTES if is_misa else FAST7_BYTES
    while True:
        if load1(boundary(0)) >= 0.30:
            time.sleep(10)
            continue
        command = ["flock", LOCK, sys.executable, str(Path(__file__).resolve()), "locked", str(options.binary),
                   str(options.source), str(archive), variant, counters]
        result = json.loads(subprocess.check_output(command, text=True))
        record(options.log, {**key, **result})
        if result["status"] == "ERROR":
            raise RuntimeError(result)
        if result["status"] == "CLEAN":
            if not result["equal"] or result["seconds"] < 1 or result["original"] != 211_947_520 or result["stored"] != expected:
                raise RuntimeError("Timed observation failed the archive arbiter")
            print(stage, round_number, variant, label, counters, f'{result["mbps"]:.2f}', flush=True)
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
            observed = POINTS[index:] + POINTS[:index]
            for variant in (observed[::-1] if index % 2 else observed):
                observe(options, "speed", variant, index + 1, variant)
    if options.mode in ("perf", "all"):
        for group in GROUPS:
            for variant in (POINTS if group == GROUPS[0] else POINTS[::-1]):
                observe(options, "perf", variant, 1, group, group)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "locked":
        binary, source, archive, variant, counters = sys.argv[2:]
        print(json.dumps(locked(binary, source, archive, 0, variant, counters, 1)))
    else:
        parser = argparse.ArgumentParser()
        parser.add_argument("mode", choices=("aa", "speed", "perf", "all"))
        for name in ("binary", "source", "archives", "log"):
            parser.add_argument(name, type=Path)
        main(parser.parse_args())
