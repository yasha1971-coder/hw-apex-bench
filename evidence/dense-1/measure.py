#!/usr/bin/env python3
"""Run the dense-1 grid in the common one-core decode harness."""

import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

SIZE = 211_947_520
PAGE = 2 * 1024 * 1024
REFERENCE = {
    "misa3": "b2e03ec05e20875dd34eae8a577a2e23ade293a523ab3da45561664fda6f1c8e",
    "misa5": "3ebf49d0ab91da7ecc64c3ed05e45e8f8e947229b0004d979fd1e3ab27760f18",
    "misa6": "7a02e62201488e8ead9d1b8c933058cf6f6afa0be7ff0829fc210d710e1114d6",
}
TARGET = {"misa5": 80_028_646, "misa6": 68_541_226}


def main():
    work, source, frozen, old_archives = (Path(p).resolve() for p in sys.argv[1:])
    if (work / "density-gate.txt").exists():
        print("BYTES STOP", flush=True)
        return
    if not (work / "bench.ok").exists():
        raise ValueError("bench not built")
    sys.path.insert(0, str(frozen.parent))
    from run import boundary, load1, record

    lock = Path.home() / "yasha-context/tools/bench-lock"
    candidates = {}
    for receipt in sorted((work / "grid").glob("*.json")):
        info = json.loads(receipt.read_text())
        archive = receipt.with_suffix(".archive")
        if not info["byte_equal"] or archive.stat().st_size != info["bytes"]:
            raise ValueError("invalid encoder receipt: " + receipt.name)
        candidates[receipt.stem] = archive
    if len(candidates) != 9:
        raise ValueError("incomplete encoder grid")
    points = {name: old_archives / ("silesia-" + name) for name in REFERENCE}
    for name, file in points.items():
        if hashlib.sha256(file.read_bytes()).hexdigest() != REFERENCE[name]:
            raise ValueError("reference hash: " + name)
    points.update({name: work / "refs" / (name + ".archive") for name in ("misa11", "misa13")})
    points.update({name: file for name, file in candidates.items() if file.stat().st_size <= TARGET["misa5"]})
    sizes = {name: path.stat().st_size for name, path in points.items()}
    for name, target in TARGET.items():
        if sizes[name] != target:
            raise ValueError("reference size: " + name)

    journal = work / "measurements.jsonl"
    keys = ("stage", "round", "point", "label")
    accepted = {}
    if journal.exists():
        for line in journal.read_text().splitlines():
            row = json.loads(line)
            if row["status"] == "CLEAN":
                key = tuple(row[k] for k in keys)
                if key in accepted:
                    raise ValueError("duplicate CLEAN observation")
                accepted[key] = row

    def observe(stage, number, point, label=""):
        key = (stage, number, point, label)
        if key in accepted:
            return accepted[key]["mbps"]
        decoder = "misa" if point.startswith("misa") else "dense"
        args = [
            "bash", str(lock), "--who", "HW-DENSE-1-" + stage, "--", sys.executable, str(frozen),
            "locked", str(work / "dense-bench"), str(source), str(points[point]), "0", decoder, "", "1",
        ]
        while True:
            if load1(boundary(0)) >= 0.30:
                time.sleep(8)
                continue
            with tempfile.TemporaryDirectory(dir=work, prefix="dense-page-") as tmp:
                page_log = Path(tmp) / "pages.tsv"
                proc = subprocess.run(args, env={**os.environ, "LC_ALL": "C", "FAST2_PAGE_LOG": str(page_log)},
                                      text=True, capture_output=True)
                if proc.returncode == 3:
                    print(proc.stderr.strip(), flush=True)
                    continue
                proc.check_returncode()
                row = dict(zip(keys, key)) | json.loads(proc.stdout)
                if page_log.exists():
                    name, *values = page_log.read_text().strip().split("\t")
                    row["pages"] = [name, *map(int, values)]
            if row["status"] == "CLEAN":
                name, size_in, huge_in, size_out, huge_out = row["pages"]
                if (name != decoder or not row["equal"] or row["seconds"] < 1 or row["original"] != SIZE
                        or row["stored"] != sizes[point] or size_in != sizes[point] or size_out < SIZE
                        or huge_in != (size_in + PAGE - 1) // PAGE * PAGE
                        or huge_out != (size_out + PAGE - 1) // PAGE * PAGE):
                    row["status"] = "ERROR"
            record(journal, row)
            if row["status"] == "ERROR":
                raise RuntimeError(row)
            if row["status"] == "CLEAN":
                accepted[key] = row
                print(stage, number, point, label, f'{row["mbps"]:.3f}', flush=True)
                return row["mbps"]
            time.sleep(8)

    def aa(stage):
        values = {label: [] for label in "AB"}
        for number in range(1, 6):
            for label in "AB" if number % 2 else "BA":
                values[label].append(observe(stage, number, "misa6", label))
        a, b = [statistics.median(values[label]) for label in "AB"]
        gap = 100 * abs(a / b - 1)
        print(stage, f"{gap:.4f}%", flush=True)
        if gap > 0.5:
            raise ValueError(f"{stage} fails A/A: {gap:.4f}%")
        return gap

    def sample(stage, order, rounds):
        values = {point: [] for point in order}
        for number in range(1, rounds + 1):
            for point in order if number % 2 else order[::-1]:
                values[point].append(observe(stage, number, point))
        return {point: {"bytes": sizes[point], "d": statistics.median(samples), "samples": samples}
                for point, samples in values.items()}

    before = aa("aa-before")
    order = ["misa6", *sorted(name for name in points if name in candidates), "misa5", "misa3", "misa11", "misa13"]
    screen = sample("screen", order, 3)
    eligible = [name for name in candidates if name in screen and screen[name]["d"] >= 9000]
    continuation = any(sizes[name] * 100 < SIZE * 34 for name in eligible)
    confirmation = {}
    if continuation:
        for ref, limit in TARGET.items():
            winner = min(eligible, key=lambda name: (
                max(sizes[name] / limit, screen[ref]["d"] / screen[name]["d"]), sizes[name], -screen[name]["d"]
            ))
            results = sample("confirm-" + ref, [ref, winner], 15)
            confirmation[ref] = {"candidate": winner, "rows": results,
                                 "joint_pass": sizes[winner] <= limit and results[winner]["d"] >= results[ref]["d"]}
    after = aa("aa-after")
    result = {"aa_before_percent": before, "aa_after_percent": after, "screen": screen,
              "continuation_pass": continuation, "confirmation": confirmation}
    (work / "speed.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
