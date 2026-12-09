#!/usr/bin/env python3
"""Recompute the joint gates and the normalized FAST-2 PMU table."""

from collections import defaultdict
from pathlib import Path
import json
import statistics
import sys


work = Path(sys.argv[1])
rows = [json.loads(line) for line in (work / "measurements.jsonl").read_text().splitlines()]
selected = json.loads((work / "selected.json").read_text())["selected"]
results = {}
ns = {"cap": 11_103_457, "a": 11_103_457, "b": selected["tokens"], "misa": 13_003_383}
original = 211_947_520
clean = [row for row in rows if row["status"] == "CLEAN"]
assert all(row["equal"] and row["original"] == original and row["seconds"] >= 1 and
           all(float(row[edge]["loadavg"].split()[0]) < .30 for edge in ("start", "end")) for row in clean)
a, b = [statistics.median(r["mbps"] for r in clean if r["stage"] == "aa" and r["label"] == label) for label in "AB"]
aa = abs(a - b) / ((a + b) / 2)
assert sum(row["stage"] == "aa" for row in clean) == 10 and aa <= 0.02

for point, tokens in ns.items():
    observations = [row for row in clean if row["point"] == point]
    speed = [r["mbps"] for r in observations if r["stage"] == "speed"]
    stats = [r for r in observations if r["stage"] == "stat"]
    assert len(speed) == 5 and all(sum(r["group"] == name for r in stats) == 3 for name in ("core", "traffic", "slots"))
    stored = {row["stored"] for row in observations}.pop()
    assert all(row["stored"] == stored for row in observations)

    rates = defaultdict(list)
    for r in stats:
        items = [line.split(";") for line in r["perf"].splitlines() if ";" in line]
        assert all(float(item[4]) == 100 for item in items)
        events = {item[2].removesuffix(":u"): int(item[0]) for item in items}
        iterations = r["iterations"]
        if r["group"] == "slots":
            slots = 6 * events["r76"]
            categories = {"retiring": events["rc1"], "bad_spec": events["r7aa"] - events["rc1"],
                          "frontend": events["r1000001a0"], "backend": events["r100001ea0"]}
            for metric, count in categories.items():
                rates[metric].append((100 * count / slots, count / (iterations * original)))
            continue
        if r["group"] == "traffic":
            combined = events["ls_dispatch.ld_st_dispatch"]
            for key in ("ls_dispatch.ld_dispatch", "ls_dispatch.store_dispatch"):
                events[key] += combined
        for metric, count in events.items():
            rates[metric].append((count / (iterations * tokens), count / (iterations * original)))
    results[point] = {
        "bytes": stored, "pct": 100 * stored / original, "tokens": tokens,
        "mbps": statistics.median(speed), "mbps_range": [min(speed), max(speed)],
        "metrics": {key: [statistics.median(values) for values in zip(*runs)] for key, runs in rates.items()},
    }

for point in ("a", "b"):
    row = results[point]
    row["gates"] = {
        "size": row["bytes"] <= original * 426 // 1000,
        "D": row["mbps"] >= results["misa"]["mbps"],
        "stores": row["metrics"]["ls_dispatch.store_dispatch"][1] <= 0.17,
    }

print(json.dumps({"aa_medians": [a, b], "aa_gap": aa, "clean": len(clean),
                  "statuses": {status: sum(r["status"] == status for r in rows)
                               for status in ("CLEAN", "LOADED", "WAIT")},
                  "rows": results}, indent=2))
