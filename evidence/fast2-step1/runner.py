#!/usr/bin/env python3
"""Run the FAST-2 stock-codec sweep with the step 0 timed-loop arbiter."""

import argparse
import json
from pathlib import Path
import statistics
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fast2-step0"))
from run import LOCK, PERF, boundary, load1, locked, record


FAST = tuple(f"ace{level}" for level in range(4, 9))
MISA = ("misa3", "misa5", "misa6")
SUITE = FAST + MISA
TOPDOWN = {
    # Zen 4, Linux perf v6.6 pipeline.json, core.json and other.json.
    "operations": "r76:u,rc0:u,rc1:u,r7aa:u",
    "dispatch-slots": "r76:u,r1000001a0:u,r100001ea0:u,r1000060a0:u",
    "backend-detail": "r76:u,r02d6:u,ra2d6:u",
    "level1-same-window": "{r76:u,rc1:u,r7aa:u,r1000001a0:u,r100001ea0:u}",
}
PERF.update(TOPDOWN)


def clean(log):
    if log.exists():
        return [row for line in log.read_text().splitlines() if (row := json.loads(line))["status"] == "CLEAN"]
    return []


def observe(options, stage, point, number, label, counters=""):
    key = {"stage": stage, "round": number, "point": point, "label": label, "counters": counters}
    for row in clean(options.log):
        if all(row[field] == value for field, value in key.items()):
            return row
    archive = options.archives / f"silesia-{point}"
    decoder = "misa" if point in MISA else "stock"
    while True:
        if load1(boundary(0)) >= 0.30:
            time.sleep(10)
            continue
        command = ["flock", LOCK, sys.executable, str(Path(__file__).resolve()), "locked",
                   str(options.binary), str(options.source), str(archive), decoder, counters]
        result = json.loads(subprocess.check_output(command, text=True))
        record(options.log, {**key, **result})
        if result["status"] == "ERROR":
            raise RuntimeError(result)
        if result["status"] == "CLEAN":
            if not result["equal"] or result["seconds"] < 1 or result["original"] != 211947520 or result["stored"] != archive.stat().st_size:
                raise RuntimeError("Invalid timed observation")
            print(stage, number, point, label, counters, f'{result["mbps"]:.2f}', flush=True)
            return result
        time.sleep(10)


def aa_delta(log):
    accepted = [row for row in clean(log) if row["stage"] == "aa"]
    if len(accepted) != 10:
        raise RuntimeError("A/A requires five complete self-pairs")
    a, b = (statistics.median(row["mbps"] for row in accepted if row["label"] == label) for label in "AB")
    return a, b, abs(a - b) / ((a + b) / 2)


def ladder(log):
    points = {}
    accepted = clean(log)
    for point in SUITE:
        rows = [row for row in accepted if row["stage"] == "speed" and row["point"] == point]
        if len(rows) != 5 or len({row["stored"] for row in rows}) != 1:
            raise RuntimeError(f"Incomplete or inconsistent speed samples for {point}")
        points[point] = {"bytes": rows[0]["stored"], "median_mbps": statistics.median(row["mbps"] for row in rows)}
    return points


def candidate(points):
    referee = points["misa3"]

    def score(point):
        row = points[point]
        size_margin = 1 - row["bytes"] / referee["bytes"]
        speed_margin = row["median_mbps"] / referee["median_mbps"] - 1
        return min(size_margin, speed_margin), row["median_mbps"], -row["bytes"]

    return max(FAST, key=score)


def suite_order(round_index):
    fast = [FAST[(index + round_index) % len(FAST)] for index in range(len(FAST))]
    misa = [MISA[(index + round_index) % len(MISA)] for index in range(len(MISA))]
    order = (fast[0], misa[0], fast[1], fast[2], misa[1], fast[3], misa[2], fast[4])
    return order[::-1] if round_index % 2 else order


def main(options):
    if options.mode in ("aa", "all"):
        for i in range(5):
            for label in ("AB" if i % 2 == 0 else "BA"):
                observe(options, "aa", "ace7", i + 1, label)
    a, b, delta = aa_delta(options.log)
    print(f"A/A {a:.3f} / {b:.3f}, delta {delta:.4%}", flush=True)
    if delta > 0.02:
        raise RuntimeError("A/A exceeded 2%")
    if options.mode in ("speed", "all"):
        for i in range(5):
            for point in suite_order(i):
                observe(options, "speed", point, i + 1, point)
    if options.mode in ("perf", "all"):
        points = ladder(options.log)
        best = candidate(points)
        print(f"Profile candidate: {best}", flush=True)
        for group in TOPDOWN:
            observe(options, "perf", best, 1, group, counters=group)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "locked":
        binary, source, archive, decoder, counters = sys.argv[2:]
        print(json.dumps(locked(binary, source, archive, 0, decoder, counters, 1)))
    else:
        parser = argparse.ArgumentParser()
        parser.add_argument("mode", choices=("aa", "speed", "perf", "all"))
        for name in ("binary", "source", "archives", "log"):
            parser.add_argument(name, type=Path)
        main(parser.parse_args())
