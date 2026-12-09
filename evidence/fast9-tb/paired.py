#!/usr/bin/env python3
"""Run the product and misa77 comparison with the original one-core runner."""

import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time


work, source, frozen = (Path(arg).resolve() for arg in sys.argv[1:])
sys.path.insert(0, str(frozen.parent))
from run import load1, boundary, record

ROUNDS = 15
PAGE = 2 * 1024 * 1024
PREFIX = Path.home() / "yasha-context/tools/bench-lock"
journal = work / "paired.jsonl"
keys = ("stage", "round", "variant", "label")
accepted = {}
if journal.exists():
    for line in journal.read_text().splitlines():
        row = json.loads(line)
        if row["status"] == "CLEAN":
            key = tuple(row[name] for name in keys)
            if key in accepted:
                raise ValueError(f"duplicate accepted observation {key}")
            accepted[key] = row


def verify(row, point, stored):
    decoder, size_in, huge_in, size_out, huge_out = row["pages"]
    if (not row["equal"] or row["seconds"] < 1 or row["original"] != 211_947_520 or row["stored"] != stored
            or decoder != point or size_in != stored or size_out < row["original"]
            or huge_in != (size_in + PAGE - 1) // PAGE * PAGE or huge_out != (size_out + PAGE - 1) // PAGE * PAGE):
        raise RuntimeError(f"paired arbiter rejected {row}")


def observe(stage, number, point, label=""):
    key = (stage, number, point, label)
    archive = work / "archives" / point
    stored = archive.stat().st_size
    if key in accepted:
        verify(accepted[key], point, stored)
        return accepted[key]["mbps"]
    command = ["bash", str(PREFIX), "--who", "HW-FAST9-1-paired", "--", sys.executable, str(frozen), "locked",
               str(work / "paired-bench"), str(source), str(archive), "0", point, "", "1"]
    while True:
        if load1(boundary(0)) >= 0.30:
            time.sleep(8)
            continue
        with tempfile.TemporaryDirectory(dir=work, prefix="pages-") as temp:
            page_log = Path(temp) / "pages.tsv"
            env = {**os.environ, "LC_ALL": "C", "FAST2_PAGE_LOG": str(page_log)}
            proc = subprocess.run(command, env=env, text=True, capture_output=True)
            if proc.returncode == 3:
                print(proc.stderr.strip(), flush=True)
                continue
            proc.check_returncode()
            row = dict(zip(keys, key)) | json.loads(proc.stdout)
            if page_log.exists():
                decoder, *sizes = page_log.read_text().strip().split("\t")
                row["pages"] = [decoder, *map(int, sizes)]
        if row["status"] == "CLEAN":
            try:
                verify(row, point, stored)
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
        for label in "AB" if number % 2 else "BA":
            values[label].append(observe(stage, number, "misa3", label))
    a, b = (statistics.median(values[label]) for label in "AB")
    gap = abs(a / b - 1)
    print(f"{stage} {a:.3f} {b:.3f} {gap:.4%}", flush=True)
    if gap > 0.005:
        raise RuntimeError(f"{stage} exceeded 0.5%")


aa("aa-before")
for number in range(1, ROUNDS + 1):
    for point in ("fast9", "misa3") if number % 2 else ("misa3", "fast9"):
        observe("speed", number, point)
aa("aa-after")
