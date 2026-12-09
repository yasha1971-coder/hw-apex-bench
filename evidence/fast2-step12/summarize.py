#!/usr/bin/env python3
"""Reproduce the FAST-2 step 12 speed, control and retired-work summaries."""

from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
import statistics
import sys

POINTS = ("misa", "A", "group2", "group4")
TOKENS = {point: 10_777_416 if point != "misa" else 13_003_383 for point in POINTS}


def summarize(path):
    attempts = [json.loads(line) for line in path.read_text().splitlines()]
    clean = [row for row in attempts if row["status"] == "CLEAN"]
    keys = [(row["stage"], row["round"], row["point"], row["label"]) for row in clean]
    if len(set(keys)) != len(keys):
        raise ValueError("duplicate accepted observations")

    controls = {}
    for stage in ("aa-before", "aa-after"):
        runs = {row["round"]: {} for row in clean if row["stage"] == stage}
        for row in clean:
            if row["stage"] == stage:
                runs[row["round"]][row["label"]] = row["mbps"]
        pairs = [values for values in runs.values() if len(values) == 2]
        if len(pairs) == 15:
            a, b = (statistics.median(row[label] for row in pairs) for label in "AB")
            gaps = [100 * (row["A"] / row["B"] - 1) for row in pairs]
            controls[stage] = {"a": a, "b": b, "gap_percent": 100 * abs(a / b - 1),
                               "min_pair_percent": min(gaps), "max_pair_percent": max(gaps)}

    speed, counters = {}, {}
    for point in POINTS:
        speed[point] = {row["round"]: row for row in clean if row["stage"] == "speed" and row["point"] == point}
        counters[point] = [row for row in clean if row["stage"] == "stat" and row["point"] == point]
    reference = speed["misa"]
    results = {}
    for point, rounds in speed.items():
        if not rounds:
            continue
        sizes = {(row["stored"], row["original"]) for row in rounds.values()}
        if len(sizes) != 1:
            raise ValueError(f"observed archive size changed for {point}")
        stored, original = sizes.pop()
        rates = [row["mbps"] for row in rounds.values()]
        paired = [(rounds[i]["mbps"], reference[i]["mbps"]) for i in sorted(rounds.keys() & reference.keys())]
        gaps = [100 * (a / b - 1) for a, b in paired]
        stats = {}
        for row in counters[point]:
            for line in row["perf"].splitlines():
                if ";" in line:
                    count, _, event, *_ = line.split(";")
                    stats.setdefault(event, []).append(int(count) / (row["iterations"] * TOKENS[point]))
        results[point] = {
            "archive_bytes": stored, "archive_percent": 100 * stored / original,
            "size_pass": Fraction(stored, original) <= Fraction(426, 1000),
            "median": statistics.median(rates), "min_mbps": min(rates), "max_mbps": max(rates),
            "pairs": len(paired), "wins": sum(a > b for a, b in paired), "ties": sum(a == b for a, b in paired),
            "pair_gaps_rounded_percent": [round(gap, 4) for gap in gaps],
            "stat_rounds": len(counters[point]),
            "per_token": {name: statistics.median(values) for name, values in stats.items()},
        }

    valid = (len(controls) == 2 and all(c["gap_percent"] <= 0.5 for c in controls.values())
             and all(len(runs) == 15 for runs in speed.values()))
    answer = {"aa": controls, "counts": dict(Counter(row["status"] for row in attempts)),
              "valid_speed": valid, "points": results}
    if valid:
        a, misa = (results[point]["median"] for point in ("A", "misa"))
        answer["vs_a_percent"] = {point: 100 * (results[point]["median"] / a - 1) for point in POINTS}
        answer["vs_misa_percent"] = {point: 100 * (results[point]["median"] / misa - 1) for point in POINTS}
        answer["target_pass"] = any(results[point]["size_pass"] and results[point]["median"] >= misa * 1.03
                                    for point in ("group2", "group4"))
        answer["group4_stop"] = results["group4"]["median"] < a * 1.015
    return answer


if __name__ == "__main__":
    print(json.dumps(summarize(Path(sys.argv[1])), indent=2))
