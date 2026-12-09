#!/usr/bin/env python3
"""Run step 9 with the prior FAST-2 locked and decode-only perf harness."""

import json
from pathlib import Path
import statistics
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fast2-step0"))
from run import LOCK, PERF, boundary, load1, locked, record


POINTS = {"cap": ("silesia-fast8-cap", "stock"), "misa": ("silesia-misa", "misa"),
          "a": ("silesia-fast8-cap", "wide"), "b": ("silesia-paired", "wide")}
GROUPS = {
    "core": "{cycles:u,instructions:u,branches:u,branch-misses:u}",
    "traffic": ("{ls_dispatch.ld_dispatch:u,ls_dispatch.store_dispatch:u,ls_dispatch.ld_st_dispatch:u,"
                "r5f43:u,l2_cache_req_stat.ls_rd_blk_c:u}"),
    "slots": "{r76:u,rc1:u,r7aa:u,r1000001a0:u,r100001ea0:u}",
}
PERF.update(GROUPS)


def suite(binary, source, archives, log, points=POINTS, aa_point="cap"):
    old = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
    accepted = {tuple(r[field] for field in ("stage", "round", "point", "label", "group")): r
                for r in old if r["status"] == "CLEAN"}
    with (archives / points["b"][0]).open("rb") as stream:
        b_decoder = "v4" if stream.read(8) == b"F2V4BLK\0" else "wide"

    def observe(stage, number, point, label="", group=""):
        key = (stage, number, point, label, group)
        if key in accepted:
            return accepted[key]
        name, variant = points[point]
        archive = archives / name
        if point == "b":
            variant = b_decoder
        command = ["flock", LOCK, sys.executable, __file__, "locked", str(binary), str(source), str(archive),
                   variant, group]
        while True:
            if load1(boundary(0)) >= 0.30:
                time.sleep(8)
                continue
            row = dict(stage=stage, round=number, point=point, label=label, group=group) | json.loads(
                subprocess.check_output(command, text=True)
            )
            record(log, row)
            if row["status"] == "ERROR":
                raise RuntimeError(row)
            if row["status"] == "CLEAN":
                if (not row["equal"] or row["seconds"] < 1 or row["original"] != 211947520
                        or row["stored"] != archive.stat().st_size):
                    raise RuntimeError("timed observation failed the arbiter")
                if group:
                    entries = [v.split(";") for v in row["perf"].splitlines() if ";" in v]
                    if len(entries) != len(GROUPS[group].strip("{}").split(",")) or any(
                        not values[0].isdigit() or float(values[4]) != 100 for values in entries
                    ):
                        raise RuntimeError(f"incomplete grouped counters: {entries}")
                print(stage, point, number, label, group, f'{row["mbps"]:.2f}', flush=True)
                accepted[key] = row
                return row
            time.sleep(8)

    pairs = [observe("aa", i + 1, aa_point, label) for i in range(5) for label in ("AB" if i % 2 == 0 else "BA")]
    a, b = (statistics.median(row["mbps"] for row in pairs if row["label"] == label) for label in "AB")
    gap = abs(a - b) / ((a + b) / 2)
    print(f"A/A {a:.3f} {b:.3f} {gap:.4%}", flush=True)
    if gap > 0.02:
        raise RuntimeError("A/A spread over 2%")

    for group, rounds in [("", 5), *((name, 3) for name in GROUPS)]:
        stage = "stat" if group else "speed"
        for i in range(rounds):
            order = tuple(points)
            start = i % len(order)
            order = order[start:] + order[:start]
            if i % 2:
                order = order[::-1]
            for point in order:
                observe(stage, i + 1, point, group=group)


if __name__ == "__main__":
    if sys.argv[1] == "locked":
        binary, source, archive, variant, group = sys.argv[2:]
        print(json.dumps(locked(binary, source, archive, 0, variant, group, 1)))
    else:
        suite(*[Path(arg).resolve() for arg in sys.argv[1:]])
