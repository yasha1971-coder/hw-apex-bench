#!/usr/bin/env python3
"""Compare one changed diagnostic condition at a time, with per-pair A/A gates."""

import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import time

CASES = {
    "reference": ("official", "huge", "steady", False),
    "malloc": ("official", "malloc", "steady", False),
    "timer": ("official", "huge", "tb", False),
    "joint": ("official-prefault", "prefault", "tb", False),
    "tuning-auto": ("tuning", "huge", "steady", False),
    "scalar": ("tuning", "huge", "steady", True),
    "reference-eager": ("official-prefault", "huge", "steady", False),
    "malloc-eager": ("official-prefault", "prefault", "steady", False),
}
FIELDS = ("original", "stored", "iterations", "first_seconds", "best_seconds", "mbps", "in_offset", "out_offset",
          "in_huge", "out_huge")
KEYS = ("case", "stage", "round", "attempt", "label")
LOCK = Path.home() / "yasha-context/tools/bench-lock"
SOURCE_SIZE = 211_947_520


def boundary():
    return {"utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "loadavg": Path("/proc/loadavg").read_text().strip(), "nproc": os.cpu_count()}


def load1(receipt):
    return float(receipt["loadavg"].split()[0])


def locked(work, source, archive, case, point):
    binary, layout, timer, scalar = CASES[case]
    before = boundary()
    # Leave headroom for one load-average update during the longer command.
    # The same end-of-observation gate applies to every case.
    start_limit = 0.23 if timer == "tb" or layout == "prefault" else 0.30
    if load1(before) >= start_limit:
        return {"status": "WAIT", "start": before}
    env = {**os.environ, "LC_ALL": "C"}
    env.pop("ACEAPEX_FAST_DEC", None)
    if scalar:
        env["ACEAPEX_FAST_DEC"] = "scalar"
    command = ["taskset", "-c", "0", str(work / binary), str(source), str(archive), point, layout, timer]
    run = subprocess.run(command, env=env, capture_output=True, text=True, timeout=25)
    after = boundary()
    if run.returncode:
        return {"status": "ERROR", "start": before, "end": after, "stderr": run.stderr}
    fields = run.stdout.strip().split("\t")
    if len(fields) != len(FIELDS) + 1 or fields[-1] != "byte-equal":
        raise ValueError(f"invalid measurement receipt: {fields}")
    values = dict(zip(FIELDS, [*map(int, fields[:3]), *map(float, fields[3:6]), *map(int, fields[6:-1])]))
    if values["original"] != SOURCE_SIZE or values["stored"] != archive.stat().st_size or values["first_seconds"] < 1:
        raise ValueError(f"unexpected source size, archive length or duration: {values}")
    return {"status": "CLEAN" if load1(after) < 0.30 else "LOADED", "start": before, "end": after,
            "byte_equal": True, **values}


def suite(work, source, archives, cases):
    log = work / "observations.jsonl"
    accepted = {}
    if log.exists():
        for line in log.read_text().splitlines():
            row = json.loads(line)
            if row["status"] == "CLEAN":
                key = tuple(row[field] for field in KEYS)
                if key in accepted:
                    raise ValueError(f"duplicate CLEAN row {key}")
                accepted[key] = row

    def observe(case, stage, number, attempt, label, point):
        key = case, stage, number, attempt, label
        if key in accepted:
            return accepted[key]["mbps"]
        command = ["bash", str(LOCK), "--who", "HW-FAST9-2-" + case, "--", sys.executable, __file__, "locked",
                   str(work), str(source), str(archives / point), case, point]
        while True:
            if load1(boundary()) >= 0.30:
                time.sleep(8)
                continue
            proc = subprocess.run(command, capture_output=True, text=True)
            if proc.returncode == 3:
                print(proc.stderr.strip(), flush=True)
                continue
            proc.check_returncode()
            row = dict(zip(KEYS, key)) | {"point": point} | json.loads(proc.stdout)
            with log.open("a") as stream:
                stream.write(json.dumps(row, sort_keys=True) + "\n")
            if row["status"] == "ERROR":
                raise RuntimeError(row)
            if row["status"] == "CLEAN":
                accepted[key] = row
                print(*key, point, f'{row["mbps"]:.3f}', flush=True)
                return row["mbps"]
            time.sleep(8)

    for case in cases:
        for number in range(1, 6):
            for attempt in range(1, 4):
                order = "AB" if number % 2 else "BA"
                a, b = sorted(((label, observe(case, "aa", number, attempt, label, "misa3")) for label in order))
                gap = abs(a[1] / b[1] - 1)
                print(case, "AA", number, attempt, f"{gap:.4%}", flush=True)
                if gap <= 0.005:
                    break
            else:
                print(case, "SKIPPED: A/A did not pass", flush=True)
                break
        else:
            for number in range(1, 6):
                order = ("fast9", "misa3") if number % 2 else ("misa3", "fast9")
                for point in order:
                    observe(case, "speed", number, 1, point, point)


if __name__ == "__main__":
    if sys.argv[1] == "locked":
        work, source, archive = (Path(arg).resolve() for arg in sys.argv[2:5])
        print(json.dumps(locked(work, source, archive, *sys.argv[5:])))
    else:
        paths = (Path(arg).resolve() for arg in sys.argv[1:4])
        cases = sys.argv[4:] or CASES
        if any(case not in CASES for case in cases):
            raise ValueError(f"unknown cases {cases}")
        suite(*paths, cases)
