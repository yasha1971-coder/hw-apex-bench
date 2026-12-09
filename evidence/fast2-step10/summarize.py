"""Check complete receipts and recompute FAST-2 distance-grid statistics."""

from collections import Counter, defaultdict
import json
from pathlib import Path
from statistics import median
import sys


work = Path(sys.argv[1])
archive_rows = json.loads((work / "candidates.json").read_text())
rows = [json.loads(line) for line in (work / "measurements.jsonl").read_text().splitlines()]
clean = [r for r in rows if r["status"] == "CLEAN"]
original = 211_947_520
size_limit = original * 426 // 1000

points_by_archive = {"silesia-paired": "b", **{
    f'silesia-distance-{a["penalty_units"]}': f'd{a["penalty_units"]}' for a in archive_rows[1:]}}
token_counts = {"b": archive_rows[0]["tokens"], "misa": 13_003_383}
for archive in archive_rows[1:]:
    points_by_archive[f'silesia-{archive["point"]}'] = points_by_archive[archive["distinct_archive"]]
    token_counts[points_by_archive[archive["distinct_archive"]]] = archive["tokens"]

assert all(r["equal"] and r["original"] == original and r["seconds"] >= 1 and
           all(float(r[end]["loadavg"].split()[0]) < .30 for end in ("start", "end")) for r in clean)
aa = [r for r in clean if r["stage"] == "aa"]
assert len(aa) == 10 and all(r["point"] == "b" for r in aa)
a, b = (median(r["mbps"] for r in aa if r["label"] == side) for side in "AB")
aa_gap = abs(a - b) / ((a + b) / 2)
assert aa_gap <= .02

results = {}
speed_by_point = {}
for point, tokens in token_counts.items():
    speed = [r for r in clean if r["point"] == point and r["stage"] == "speed"]
    stats = [r for r in clean if r["point"] == point and r["stage"] == "stat"]
    assert len(speed) == 5 and Counter(r["group"] for r in stats) == {"core": 3, "traffic": 3, "slots": 3}
    sizes = {r["stored"] for r in speed + stats}
    assert len(sizes) == 1
    stored = sizes.pop()
    speed_by_point[point] = {r["round"]: r["mbps"] for r in speed}
    assert set(speed_by_point[point]) == {1, 2, 3, 4, 5}
    counters = defaultdict(list)
    for row in stats:
        fields = [line.split(";") for line in row["perf"].splitlines() if ";" in line]
        assert all(float(item[4]) == 100 for item in fields)
        events = {item[2].removesuffix(":u"): int(item[0]) for item in fields}
        it = row["iterations"]
        if row["group"] == "slots":
            slots = 6 * events["r76"]
            for key, count in {
                "retiring": events["rc1"], "bad_spec": events["r7aa"] - events["rc1"],
                "frontend": events["r1000001a0"], "backend": events["r100001ea0"],
            }.items():
                counters[key].append((100 * count / slots, count / (it * original)))
            continue
        if row["group"] == "traffic":
            combined = events["ls_dispatch.ld_st_dispatch"]
            events["ls_dispatch.ld_dispatch"] += combined
            events["ls_dispatch.store_dispatch"] += combined
        for key, value in events.items():
            counters[key].append((value / (it * tokens), value / (it * original)))
    results[point] = {
        "bytes": stored, "pct": stored * 100 / original, "tokens": tokens,
        "D": median(r["mbps"] for r in speed),
        "D_range": [min(r["mbps"] for r in speed), max(r["mbps"] for r in speed)],
        "metrics": {key: [median(col) for col in zip(*samples)] for key, samples in counters.items()},
    }
assert len(clean) == 10 + 14 * len(results)
for point, result in results.items():
    result["size_pass"] = result["bytes"] <= size_limit
    result["D_pass"] = result["D"] >= results["misa"]["D"]
    pairs = [speed_by_point[point][i] / speed_by_point["misa"][i] for i in range(1, 6)]
    result["wins_vs_misa"] = sum(ratio >= 1 for ratio in pairs)
    result["paired_ratio_vs_misa"] = median(pairs)

print(json.dumps({"A/A": {"medians": [a, b], "gap": aa_gap}, "statuses": Counter(r["status"] for r in rows),
                  "points": results, "candidates": archive_rows, "aliases": points_by_archive}, indent=2))
