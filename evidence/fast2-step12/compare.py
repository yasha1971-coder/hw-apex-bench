#!/usr/bin/env python3
"""Compare the grouped decoders against frozen A and misa77 on the locked host."""

import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

previous = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(previous / "fast2-step0"))
from run import LOCK, boundary, load1, record

RUNNER = previous / "fast2-step0" / "run.py"
POINTS = {
    "A": ("baseline-bench", "silesia-distance-4", "wide"),
    "group2": ("group-bench", "silesia-distance-4", "group2"),
    "group4": ("group-bench", "silesia-distance-4", "group4"),
    "misa": ("baseline-bench", "silesia-misa", "misa"),
}
PAGE = 2 * 1024 * 1024
SOURCE_SIZE = 211_947_520
ROUNDS = 15


def validate(row, variant, stored):
    name, size_in, huge_in, size_out, huge_out = row["pages"]
    if (not row["equal"] or row["seconds"] < 1 or row["original"] != SOURCE_SIZE
            or row["stored"] != stored or name != variant or size_in != stored
            or size_out != SOURCE_SIZE or huge_in != (size_in + PAGE - 1) // PAGE * PAGE
            or huge_out != (size_out + PAGE - 1) // PAGE * PAGE):
        raise RuntimeError(f"timing arbiter rejected: {row}")
    if "perf" in row:
        counters = [line.split(";") for line in row["perf"].splitlines() if ";" in line]
        if len(counters) != 4 or any(not fields[0].isdigit() or float(fields[4]) != 100 for fields in counters):
            raise RuntimeError(f"incomplete PMU receipt: {counters}")


def run(work, source):
    journal = work / "measurements.jsonl"
    columns = ("stage", "round", "point", "label")
    accepted = {}
    if journal.exists():
        for line in journal.read_text().splitlines():
            row = json.loads(line)
            if row["status"] == "CLEAN":
                key = tuple(row[field] for field in columns)
                if key in accepted:
                    raise RuntimeError(f"duplicate CLEAN observation: {key}")
                accepted[key] = row

    def observe(stage, number, point, label=""):
        key = stage, number, point, label
        binary, filename, variant = POINTS[point]
        archive = work / "archives" / filename
        stored = archive.stat().st_size
        if key in accepted:
            validate(accepted[key], variant, stored)
            return accepted[key]["mbps"]
        events = "core" if stage == "stat" else ""
        command = ["flock", LOCK, sys.executable, str(RUNNER), "locked", str(work / binary), str(source),
                   str(archive), "0", variant, events, "1"]
        while True:
            if load1(boundary(0)) >= 0.30:
                time.sleep(8)
                continue
            with tempfile.TemporaryDirectory(dir=work, prefix="pages-") as temp:
                receipt = Path(temp) / "pages.tsv"
                env = {**os.environ, "LC_ALL": "C", "FAST2_PAGE_LOG": str(receipt)}
                result = json.loads(subprocess.check_output(command, env=env, text=True))
                if receipt.exists():
                    decoder, *sizes = receipt.read_text().strip().split("\t")
                    result["pages"] = [decoder, *map(int, sizes)]
            row = dict(zip(columns, key)) | result
            if row["status"] == "CLEAN":
                try:
                    validate(row, variant, stored)
                except (RuntimeError, KeyError, ValueError):
                    row["status"] = "ERROR"
                    record(journal, row)
                    raise
                accepted[key] = row
            record(journal, row)
            if row["status"] == "ERROR":
                raise RuntimeError(row)
            if row["status"] == "CLEAN":
                print(*key, f'{row["mbps"]:.3f}', flush=True)
                return row["mbps"]
            time.sleep(8)

    def aa(stage):
        values = {label: [] for label in "AB"}
        for number in range(1, ROUNDS + 1):
            for label in ("AB" if number % 2 else "BA"):
                values[label].append(observe(stage, number, "misa", label))
        a, b = (statistics.median(values[label]) for label in "AB")
        gap = abs(a / b - 1)
        print(f"{stage} {a:.3f} {b:.3f} {gap:.4%}", flush=True)
        if gap > 0.005:
            raise RuntimeError(f"{stage} exceeds 0.5%")

    def order(number):
        first = ("A", "group2") if ((number - 1) // 2) % 2 == 0 else ("group2", "A")
        points = (*first, "misa", "group4")
        return points if number % 2 else points[::-1]

    aa("aa-before")
    for number in range(1, ROUNDS + 1):
        for point in order(number):
            observe("speed", number, point)
    aa("aa-after")
    for number in range(1, 4):
        for point in order(number):
            observe("stat", number, point)


if __name__ == "__main__":
    run(*(Path(argument).resolve() for argument in sys.argv[1:]))
