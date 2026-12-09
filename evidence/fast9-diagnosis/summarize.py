#!/usr/bin/env python3
"""Summarize valid five-pair comparisons and their separate A/A gates."""

from collections import Counter
import json
from pathlib import Path
import statistics
import sys

from run import CASES, KEYS, load1


def summarize(path):
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    clean = {}
    for row in rows:
        if row["status"] != "CLEAN":
            continue
        if not row["byte_equal"] or max(load1(row[k]) for k in ("start", "end")) >= 0.30:
            raise ValueError(f"invalid CLEAN record {row}")
        key = tuple(row[k] for k in KEYS)
        if key in clean:
            raise ValueError(f"duplicate observation {key}")
        clean[key] = row

    out = {"counts": dict(Counter(row["status"] for row in rows)), "cases": {}}
    for case in CASES:
        accepted = []
        rejected = []
        for number in range(1, 6):
            for attempt in range(1, 4):
                a, b = (clean.get((case, "aa", number, attempt, label)) for label in "AB")
                if a is None or b is None:
                    break
                gap = 100 * abs(a["mbps"] / b["mbps"] - 1)
                row = {"pair": number, "attempt": attempt, "gap_percent": gap}
                if gap <= 0.5:
                    accepted.append(row)
                    break
                rejected.append(row)
        case_out = {"aa": accepted, "aa_rejected": rejected}
        speed = [{point: clean.get((case, "speed", i, 1, point)) for point in ("fast9", "misa3")} for i in range(1, 6)]
        if len(accepted) == 5 and all(all(pair.values()) for pair in speed):
            fast9, misa3 = (statistics.median(pair[p]["mbps"] for pair in speed) for p in ("fast9", "misa3"))
            case_out.update(fast9=fast9, misa3=misa3, margin_percent=100 * (fast9 / misa3 - 1),
                            pairs=[{p: pair[p]["mbps"] for p in pair} for pair in speed],
                            wins=sum(pair["fast9"]["mbps"] > pair["misa3"]["mbps"] for pair in speed),
                            backing={p: [[pair[p][field] for field in ("in_offset", "out_offset", "in_huge", "out_huge")]
                                         for pair in speed] for p in ("fast9", "misa3")})
        out["cases"][case] = case_out
    reference = out["cases"]["reference"].get("margin_percent")
    eager_reference = out["cases"]["reference-eager"].get("margin_percent")
    for name, case in out["cases"].items():
        base = eager_reference if name in ("joint", "reference-eager", "malloc-eager") else reference
        if base is not None and "margin_percent" in case:
            case["delta_vs_reference_pp"] = case["margin_percent"] - base
    control = out["cases"]["tuning-auto"].get("margin_percent")
    scalar = out["cases"]["scalar"].get("margin_percent")
    if control is not None and scalar is not None:
        out["scalar_delta_vs_tuning_pp"] = scalar - control
    return out


if __name__ == "__main__":
    print(json.dumps(summarize(Path(sys.argv[1])), indent=2))
