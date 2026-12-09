#!/usr/bin/env python3
"""Validate and summarize the paired Silesia journal."""

from collections import Counter
import json
from pathlib import Path
from statistics import median
import sys


def summarize(path):
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    accepted = {}
    for row in rows:
        if row["status"] != "CLEAN":
            continue
        key = tuple(row[field] for field in ("stage", "round", "label", "variant"))
        if key in accepted:
            raise ValueError(f"duplicate observation {key}")
        if not row["equal"] or row["seconds"] < 1 or max(float(row[k]["loadavg"].split()[0]) for k in ("start", "end")) >= 0.3:
            raise ValueError(f"invalid CLEAN observation {key}")
        accepted[key] = row

    aa = {}
    for stage in ("aa-before", "aa-after"):
        pairs = [{label: accepted.get((stage, i, label, "misa3")) for label in "AB"} for i in range(1, 16)]
        if not all(all(pair.values()) for pair in pairs):
            continue
        a, b = (median(pair[label]["mbps"] for pair in pairs) for label in "AB")
        pair_gaps = [100 * (pair["A"]["mbps"] / pair["B"]["mbps"] - 1) for pair in pairs]
        aa[stage] = {"a": a, "b": b, "gap_percent": 100 * abs(a / b - 1),
                     "pair_min_percent": min(pair_gaps), "pair_max_percent": max(pair_gaps)}
    result = {"counts": dict(Counter(row["status"] for row in rows)), "aa": aa}
    speed = [{point: accepted.get(("speed", i, "", point)) for point in ("fast9", "misa3")} for i in range(1, 16)]
    if all(all(pair.values()) for pair in speed):
        fast9, misa3 = (median(pair[p]["mbps"] for pair in speed) for p in ("fast9", "misa3"))
        result["speed"] = {
            "fast9": fast9, "misa3": misa3, "ratio": fast9 / misa3,
            "pairs": [{"fast9": a["mbps"], "misa3": b["mbps"], "gap_percent": 100 * (a["mbps"] / b["mbps"] - 1)}
                      for a, b in (pair.values() for pair in speed)],
            "wins": sum(pair["fast9"]["mbps"] > pair["misa3"]["mbps"] for pair in speed),
        }
    result["valid"] = len(aa) == 2 and all(c["gap_percent"] <= 0.5 for c in aa.values()) and "speed" in result
    return result


if __name__ == "__main__":
    print(json.dumps(summarize(Path(sys.argv[1])), indent=2))
