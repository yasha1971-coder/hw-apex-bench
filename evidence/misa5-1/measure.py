#!/usr/bin/env python3
"""Screen size-eligible v3 archives and confirm the densest qualifying point."""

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
CEILING = 81_418_208
PAGE = 2 * 1024 * 1024
TARGET = 80_028_646
REFERENCE = {
    "misa3": "b2e03ec05e20875dd34eae8a577a2e23ade293a523ab3da45561664fda6f1c8e",
    "misa5": "3ebf49d0ab91da7ecc64c3ed05e45e8f8e947229b0004d979fd1e3ab27760f18",
    "misa6": "7a02e62201488e8ead9d1b8c933058cf6f6afa0be7ff0829fc210d710e1114d6",
}


def main():
    work, source, stock, bench, frozen, references = (Path(arg).resolve() for arg in sys.argv[1:])
    sys.path.insert(0, str(frozen.parent))
    from run import boundary, load1, record

    lock = Path.home() / "yasha-context/tools/bench-lock"
    journal = work / "measurements.jsonl"
    keys = ("stage", "round", "point", "label")
    points = {key: references / ("silesia-" + key) for key in REFERENCE}
    initial = "w1024-l0-m5"
    candidates = {initial: work / "optimal.archive"}
    for path in sorted((work / "grid").glob("*.ok")):
        if path.stem.endswith("-m5"):
            candidates[path.stem] = path.with_suffix(".archive")
    if not (work / "grid.ok").exists() or len(candidates) != 6:
        raise ValueError("incomplete grid")
    for name, path in points.items():
        if hashlib.sha256(path.read_bytes()).hexdigest() != REFERENCE[name]:
            raise ValueError("reference SHA-256 differs: " + name)
    points.update({name: path for name, path in candidates.items() if path.stat().st_size <= CEILING})
    accepted = {}
    if journal.exists():
        for line in journal.read_text().splitlines():
            row = json.loads(line)
            if row["status"] == "CLEAN":
                key = tuple(row[name] for name in keys)
                if key in accepted:
                    raise ValueError("duplicate CLEAN observation")
                accepted[key] = row

    def observe(stage, number, point, label=""):
        key = (stage, number, point, label)
        archive = points[point]
        stored = archive.stat().st_size
        # This legacy runner label selects the misa77 decode API for any level.
        decoder = "misa3" if point in REFERENCE else "fast9"
        if key in accepted:
            return accepted[key]["mbps"]
        args = ["bash", str(lock), "--who", "HW-MISA5-1-" + stage, "--", sys.executable, str(frozen),
                "locked", str(bench), str(source), str(archive), "0", decoder, "", "1"]
        while True:
            if load1(boundary(0)) >= 0.30:
                time.sleep(8)
                continue
            with tempfile.TemporaryDirectory(dir=work, prefix="page-") as tmp:
                page_log = Path(tmp) / "pages.tsv"
                env = {**os.environ, "LC_ALL": "C", "FAST2_PAGE_LOG": str(page_log)}
                proc = subprocess.run(args, env=env, capture_output=True, text=True)
                if proc.returncode == 3:
                    print(proc.stderr.strip(), flush=True)
                    continue
                proc.check_returncode()
                row = dict(zip(keys, key)) | json.loads(proc.stdout)
                if page_log.exists():
                    name, *values = page_log.read_text().strip().split("\t")
                    row["pages"] = [name, *map(int, values)]
            if row["status"] == "CLEAN":
                _, size_in, huge_in, size_out, huge_out = row["pages"]
                if (row["pages"][0] != decoder or not row["equal"] or row["seconds"] < 1
                        or row["original"] != SIZE or row["stored"] != stored or size_in != stored
                        or size_out < SIZE or huge_in != (size_in + PAGE - 1) // PAGE * PAGE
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
        data = {label: [] for label in "AB"}
        for number in range(1, 6):
            for label in "AB" if number % 2 else "BA":
                data[label].append(observe(stage, number, "misa5", label))
        a, b = [statistics.median(data[label]) for label in "AB"]
        gap = abs(a / b - 1)
        print(stage, f"{gap:.4%}", flush=True)
        if gap > 0.005:
            raise ValueError(f"{stage} exceeds 0.5%")
        return 100 * gap

    def rows(stage, order, rounds):
        values = {point: [] for point in order}
        for number in range(1, rounds + 1):
            for point in order if number % 2 else order[::-1]:
                values[point].append(observe(stage, number, point))
        return {point: {"bytes": points[point].stat().st_size, "d": statistics.median(samples), "samples": samples}
                for point, samples in values.items()}

    before = aa("aa-before")
    order = ["misa5", *sorted(name for name in points if name not in REFERENCE), "misa3", "misa6"]
    screen = rows("screen", order, 5)

    def select():
        eligible = [name for name, row in screen.items() if name not in REFERENCE and row["d"] >= 9000]
        return min(eligible, key=lambda name: (screen[name]["bytes"], -screen[name]["d"]), default=None)

    winner = select()
    if winner is not None:
        window, weight, _ = winner.split("-")
        extra = winner[:-1] + "6"
        subprocess.run(["bash", str(work / "grid.sh"), str(work), str(source), str(stock),
                        window[1:], weight[1:], "6"], check=True)
        candidates[extra] = work / "grid" / (extra + ".archive")
        if candidates[extra].stat().st_size <= CEILING:
            points[extra] = candidates[extra]
            screen[extra] = rows("minimum-6", ["misa5", extra], 5)[extra]
            winner = select()
    confirmed = rows("confirm", ["misa5", winner], 15) if winner else None
    after = aa("aa-after")
    output = {
        "aa_before_percent": before, "aa_after_percent": after, "screen": screen,
        "candidate_sizes": {name: path.stat().st_size for name, path in candidates.items()},
        "winner": winner, "confirmation": confirmed,
        "joint_pass": bool(winner and confirmed[winner]["bytes"] <= TARGET and confirmed[winner]["d"] >= confirmed["misa5"]["d"]),
    }
    (work / "speed.json").write_text(json.dumps(output, indent=2) + "\n")


if __name__ == "__main__":
    main()
