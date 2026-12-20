#!/usr/bin/env python3
"""Audit BLIZZ-3 admission and predictions using exact raw fractions."""

import argparse
from collections import Counter
from fractions import Fraction
import csv
import json
from pathlib import Path
from statistics import median

from reduce import result_table
from run import BLOCKS, CODECS, MODES, ROUNDS, START_LOAD, FOREIGN_MAX, cell_name, sha256


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def exact(value):
    return None if value is None else {"numerator": value.numerator, "denominator": value.denominator,
                                       "decimal": float(value)}


def admission_audit(work, inputs):
    admissions = read_jsonl(work/"admission.jsonl")
    open_batch = None
    ready = {item["id"]: [] for item in inputs}
    for event in admissions:
        if "batch" not in event:
            require(event["status"] == "WAIT_FOREIGN" and event["max_foreign_pct"] > FOREIGN_MAX,
                    "invalid cell admission wait")
            require(open_batch is not None, "foreign wait outside batch")
            continue
        expected = event["batch"]
        status = event["status"]
        if status in ("ADMIT","WAIT"):
            require(open_batch is None, "overlapping input batches")
            allowed = event["load1"] < START_LOAD and event["max_foreign_pct"] <= FOREIGN_MAX
            require(allowed == (status == "ADMIT"), "batch admission decision mismatch")
            if status == "ADMIT":
                open_batch = event
        else:
            require(status == "RELEASE" and open_batch is not None and
                    open_batch["batch"] == expected, "release mismatch")
            ready[expected].append((open_batch["utc"],event["utc"]))
            open_batch = None
    require(open_batch is None, "unclosed admitted batch")
    checked = 0
    for path in (work/"attempts").glob("*.jsonl"):
        r = read_jsonl(path)
        first, end = r[0],r[-1]
        start_time = first["start"]["utc"]
        end_time = end["end"]["utc"]
        matching = [(left,right) for left,right in ready[first["input_id"]] if left <= start_time <= end_time <= right]
        require(len(matching) == 1, f"attempt outside a unique admitted batch: {path.name}")
        checked += 1
    return {"batches": sum(len(a) for a in ready.values()), "attempts": checked,
            "waits": sum(r["status"] in ("WAIT","WAIT_FOREIGN") for r in admissions)}


def independent_gate_audit(work, gates, summary):
    lookup = {(g["input_id"],g["codec"],g["block"],g["mode"]):g for g in gates}
    observed = {(row["input_id"],row["codec"],row["block_bytes"],row["mode"]):row for row in summary}
    counts = Counter()
    for path in (work/"attempts").glob("*.jsonl"):
        records = read_jsonl(path)
        if records[-1]["status"] != "CLEAN":
            continue
        first = records[0]
        key = (first["input_id"],first["codec"],first["block"])
        for mode in MODES:
            medians = {}
            for arm in ("A","B"):
                samples = [event["sample"] for event in records[1:-1] if event["sample"]["mode"] == mode and
                           event["sample"]["arm"] == arm]
                require(len(samples) == ROUNDS, "invalid arm inventory")
                d = median(Fraction(s["input_bytes"] * s["count"] * 1000, s["elapsed_ns"]) for s in samples)
                medians[arm] = {"D":d}
                if mode != "8":
                    distributions = [sorted(s["latency_samples_ns"]) for s in samples]
                    medians[arm]["p50"] = median(values[499] for values in distributions)
                    medians[arm]["p99"] = median(values[989] for values in distributions)
            gate = lookup[(*key,mode)]
            row = observed[(*key,mode)]
            checks = {}
            for metric in medians["A"]:
                a,b = medians["A"][metric],medians["B"][metric]
                spread = abs(Fraction(b)/Fraction(a)-1)
                passed = spread <= Fraction(3,100)
                checks[metric] = passed
                require(passed == gate["pass"][metric], f"independent exact A/A mismatch: {key}/{mode}/{metric}")
                counts[f"{metric}_tested"] += 1
                counts[f"{metric}_gate_pass"] += int(passed)
            for metric, field in (("D","D_MB_s"),("p50","p50_us"),("p99","p99_us")):
                reportable = checks.get(metric,False) and checks["D"]
                require(bool(row[field]) == reportable, f"reporting gate mismatch: {key}/{mode}/{metric}")
                if reportable:
                    counts[f"{metric}_reported"] += 1
    return dict(counts)


def evaluate(work, out):
    inputs = read_json(work/"inputs.json")["inputs"]
    summary, values, gates, statuses = result_table(work,out)
    counters = independent_gate_audit(work,gates,summary)
    admission = admission_audit(work,inputs)
    records = {}
    archive_paths = work/"archives"
    if archive_paths.is_dir():
        archive_manifest = read_json(work/"archive-manifest.json")
        for name, meta in archive_manifest.items():
            path = archive_paths/(name+".blosc")
            require(path.stat().st_size == meta["stored_bytes"] and sha256(path) == meta["archive_sha256"],
                    f"archive digest mismatch: {name}")
        records["archive_files_rechecked"] = len(archive_manifest)
    pairs = {"P1_1x8_D128_over_D256": [], "P2_8x1_over_1x8": [], "P2_8x1_D256_over_D128": []}
    for item in inputs:
        for codec in CODECS:
            def d(block,mode):
                return values[(item["id"],codec,block,mode)]["D"]
            low,high = BLOCKS
            definitions = [
                ("P1_1x8_D128_over_D256",None,d(low,"8"),d(high,"8")),
                *[("P2_8x1_over_1x8",block,d(block,"8x1"),d(block,"8")) for block in BLOCKS],
                ("P2_8x1_D256_over_D128",None,d(high,"8x1"),d(low,"8x1"))
            ]
            for metric,block,a,b in definitions:
                pairs[metric].append({"input":item["id"],"codec":codec,"block":block,
                                      "ratio":a/b if a is not None and b is not None else None})
    for name,p in pairs.items():
        expected = len(p)
        available = [value["ratio"] for value in p if value["ratio"] is not None]
        eligible = len(available)
        sufficient = eligible*2 >= expected
        m = median(available) if available else None
        win_count = sum(x>1 for x in available)
        details = {"registered":expected,"eligible":eligible,"excluded":expected-eligible,
                   "median_ratio":exact(m),"wins_gt_1":win_count,"ties_eq_1":sum(x==1 for x in available),
                   "pairs":[{**x,"ratio":exact(x["ratio"])} for x in p]}
        if not sufficient:
            hw = coordinator = "UNASSESSED"
        elif name.startswith("P1"):
            hw = "HIT" if m > Fraction(103,100) else "MISS"
            coordinator = "HIT" if Fraction(103,100) <= m <= Fraction(110,100) else "MISS"
        elif name == "P2_8x1_over_1x8":
            hw = coordinator = "HIT" if win_count*2 > eligible else "MISS"
        else:
            hw = coordinator = "HIT" if m>=1 else "MISS"
        details.update({"HW_verdict":hw,"coordinator_component_verdict":coordinator})
        records[name] = details
    p2_components = [records[name]["coordinator_component_verdict"] for name in
                     ("P2_8x1_over_1x8","P2_8x1_D256_over_D128")]
    records["coordinator_P2_joint"] = ("UNASSESSED" if "UNASSESSED" in p2_components else
                                        "HIT" if all(v=="HIT" for v in p2_components) else "MISS")
    records["gate_counts"] = counters
    records["admission_audit"] = admission
    records["attempt_counts"] = dict(statuses)
    out.mkdir(parents=True,exist_ok=True)
    (out/"predictions.json").write_text(json.dumps(records,indent=2)+"\n",encoding="utf-8")
    lines = ["## Preregistered predictions and exact denominators","","| Forecast | Eligible / registered | Median ratio | Wins / eligible | HW verdict | Coordinator component verdict |",
             "| --- | ---: | ---: | ---: | --- | --- |"]
    for name in pairs:
        v = records[name]
        ratio = v["median_ratio"]
        lines.append(f"| {name} | {v['eligible']}/{v['registered']} | {ratio['decimal']:.6f}× | {v['wins_gt_1']}/{v['eligible']} | {v['HW_verdict']} | {v['coordinator_component_verdict']} |" if ratio else
                     f"| {name} | {v['eligible']}/{v['registered']} | — | — | {v['HW_verdict']} | {v['coordinator_component_verdict']} |")
    lines += ["",f"Coordinator P2 joint: {records['coordinator_P2_joint']}. All decisions use exact rational numbers before rounding.",
              f"Independent A/A audit: D {counters.get('D_gate_pass',0)}/120; p50 {counters.get('p50_gate_pass',0)}/80, p99 {counters.get('p99_gate_pass',0)}/80; actually reported D {counters.get('D_reported',0)}, p50 {counters.get('p50_reported',0)}, p99 {counters.get('p99_reported',0)}.",
              f"Admission audit: {admission['attempts']} attempts in {admission['batches']} admitted input batches; {admission['waits']} admission waits.",""]
    (out/"PREDICTIONS.md").write_text("\n".join(lines),encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    evaluate(args.work.resolve(strict=True),args.output)
