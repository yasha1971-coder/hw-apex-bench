#!/usr/bin/env python3
"""Reconstruct the BLIZZ-3 table from the retained raw attempts."""

import argparse
from collections import Counter
import csv
from fractions import Fraction
import json
import math
from pathlib import Path
from statistics import median

from run import BLOCKS, CODECS, MODES, ROUNDS, MAX_ATTEMPTS, FOREIGN_MAX, START_LOAD, cell_name, sequence, sha256

AA_LIMIT = Fraction(3, 100)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def gap(a, b):
    return abs(b/a - 1)


def nearest_rank(samples, numerator, denominator):
    ordered = sorted(samples)
    return ordered[(len(ordered) * numerator + denominator-1)//denominator - 1]


def check_sample(sample, item, codec, block, manifest, mode, repeat, arm):
    require(sample["input_bytes"] == item["bytes"] and sample["codec"] == codec and
            sample["typesize"] == 2 and sample["requested_block"] == sample["actual_block"] == block and
            sample["stored_bytes"] == manifest["stored_bytes"], "sample geometry/identity mismatch")
    require((sample["repeat"], sample["arm"], sample["mode"]) == (repeat, arm, mode), "sample order mismatch")
    require(sample["byte_equal"] is True, "non-byte-exact sample")
    expected_readers = 8 if mode == "8x1" else 1
    expected_threads = 8 if mode == "8" else 1
    require((sample["readers"], sample["nthreads"]) == (expected_readers, expected_threads),
            "unexpected reader arrangement")
    parts = sample["reader_metrics"]
    require(len(parts) == expected_readers and
            {p["reader"] for p in parts} == set(range(expected_readers)), "incorrect reader inventory")
    require(min(p["start_ns"] for p in parts) == sample["start_ns"] and
            max(p["end_ns"] for p in parts) == sample["end_ns"], "wrong wall interval")
    require(sample["end_ns"]-sample["start_ns"] == sample["elapsed_ns"], "wrong elapsed")
    require(all(p["end_ns"]-p["start_ns"] == p["elapsed_ns"] >= 1_000_000_000 and
                p["warm_ns"] >= 250_000_000 and p["count"] > 0 and p["warm_count"] > 0
                for p in parts), "insufficient warmup/timing")
    require(sum(p["count"] for p in parts) == sample["count"], "incorrect total reads")
    for p in parts:
        expected = 0 if mode == "8" else 1000//expected_readers
        require(len(p["latency_samples_ns"]) == expected and
                all(type(s) is int and s > 0 for s in p["latency_samples_ns"]),
                "wrong latency sample inventory")
    latency = sum((p["latency_samples_ns"] for p in parts), [])
    require(latency == sample["latency_samples_ns"], "flat latency samples differ from per-reader receipts")
    rate = Fraction(item["bytes"] * sample["count"] * 1000, sample["elapsed_ns"])
    require(math.isclose(float(rate), sample["throughput_MB_s"], rel_tol=1e-10),
            "incorrect reported throughput")
    cpu = Fraction(sample["process_cpu_ns"], sample["elapsed_ns"])
    require(math.isclose(float(cpu), sample["process_cpu_ratio"], rel_tol=1e-10),
            "incorrect process CPU ratio")
    value = {"D": rate, "cpu": cpu}
    if latency:
        value["p50"] = nearest_rank(latency, 1, 2)
        value["p99"] = nearest_rank(latency, 99, 100)
    return value


def measure_arm(samples, arm, mode, metric):
    return median(v[metric] for (r, a, m), v in samples.items() if a == arm and m == mode)


def format_value(value, digits=6):
    return "" if value is None else f"{float(value):.{digits}f}"


def percent(value):
    return format_value(value*100)


def csv_write(path, data):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)


def result_table(work, output):
    inputs = read_json(work / "inputs.json")["inputs"]
    archives = read_json(work / "archive-manifest.json")
    identity = read_json(work / "runner-identity.json")
    require(identity["passport_sha256"] == sha256(work/"passport.json") and
            identity["inputs_sha256"] == sha256(work/"inputs.json"), "passport or manifest changed")
    cpus = ",".join(str(cpu["cpu"]) for cpu in identity["topology"])
    expected_names = {cell_name(item, codec, block) for item in inputs for codec in CODECS for block in BLOCKS}
    require(set(archives) == expected_names, "archive inventory incomplete")
    statuses = Counter()
    gates = []
    summary = []
    values = {}
    seen_paths = set()
    for item in inputs:
        for codec in CODECS:
            for block in BLOCKS:
                name = cell_name(item, codec, block)
                archive = archives[name]
                require(archive["input_bytes"] == item["bytes"] and archive["typesize"] == 2 and
                        archive["requested_block"] == archive["actual_block"] == block and
                        archive["codec"] == codec and archive["byte_equal"] is True and
                        archive["deterministic"] is True and archive["truncation_rejected"] is True and
                        archive["stored_bytes"] > 0, "archive control failed")
                files = sorted((work/"attempts").glob(name+".a*.jsonl"))
                require(len(files) <= MAX_ATTEMPTS, "too many attempts")
                admitted = []
                previous_status = None
                for number, path in enumerate(files, 1):
                    seen_paths.add(path)
                    receipt = rows(path)
                    require(len(receipt) >= 2 and receipt[0]["kind"] == "begin" and
                            receipt[-1]["kind"] == "end", "incomplete attempt")
                    begin, end = receipt[0], receipt[-1]
                    require(begin["name"] == name and begin["attempt"] == number and
                            begin["input_id"] == item["id"] and begin["codec"] == codec and
                            begin["block"] == block and
                            begin["archive_sha256"] == archive["archive_sha256"], "wrong attempt identity")
                    require(number == 1 or previous_status == "LOADED", "non-LOADED retry")
                    status = end["status"]
                    previous_status = status
                    statuses[status] += 1
                    require(status in ("CLEAN","LOADED"), "benchmark ERROR")
                    require(begin["start"]["max_foreign_pct"] <= FOREIGN_MAX, "start foreign load")
                    require((end["end"]["max_foreign_pct"] <= FOREIGN_MAX) == (status == "CLEAN"),
                            "wrong load decision")
                    samples = {}
                    events = receipt[1:-1]
                    expected = list(sequence())
                    require(len(events) == len(expected), "incomplete timed series")
                    for event, (repeat, arm, mode) in zip(events, expected):
                        require(event["kind"] == "sample" and event["sample"]["cpu_list"] == cpus,
                                "wrong CPU pin or event")
                        samples[(repeat, arm, mode)] = check_sample(event["sample"], item, codec, block,
                                                                   archive, mode, repeat, arm)
                    if status == "CLEAN":
                        admitted.append((path, samples))
                require(len(admitted) == 1, f"missing/duplicate CLEAN series: {name}")
                path, samples = admitted[0]
                for mode in MODES:
                    med_a = {metric: measure_arm(samples, "A", mode, metric)
                             for metric in (("D", "cpu") if mode == "8" else ("D", "cpu","p50","p99"))}
                    med_b = {metric: measure_arm(samples, "B", mode, metric) for metric in med_a}
                    spreads = {metric: gap(Fraction(med_a[metric]), Fraction(med_b[metric]))
                               for metric in med_a if metric != "cpu"}
                    passed = {metric: spread <= AA_LIMIT for metric, spread in spreads.items()}
                    # Preserve every raw observation even when a metric is unstable.
                    d = med_a["D"] if passed["D"] else None
                    p50 = med_a.get("p50") if passed["D"] and passed.get("p50") else None
                    p99 = med_a.get("p99") if passed["D"] and passed.get("p99") else None
                    record = {"D": d, "p50": p50, "p99": p99,
                              "bytes": archive["stored_bytes"], "cpu": med_a["cpu"]}
                    values[(item["id"], codec, block, mode)] = record
                    link = path.relative_to(work).as_posix()
                    gate = {"input_id": item["id"], "codec": codec, "block": block, "mode": mode,
                            "receipt": link, "A": {m: float(v) for m,v in med_a.items()},
                            "B": {m: float(v) for m,v in med_b.items()},
                            "spreads_percent": {m: float(v*100) for m,v in spreads.items()}, "pass": passed}
                    gates.append(gate)
                    summary.append({"input_id": item["id"], "input_bytes": item["bytes"],
                                    "input_sha256": item["sha256"], "codec": codec, "block_bytes": block,
                                    "stored_bytes": archive["stored_bytes"],
                                    "archive_sha256": archive["archive_sha256"],
                                    "ratio": format_value(Fraction(item["bytes"], archive["stored_bytes"]),9),
                                    "mode": mode, "readers": 8 if mode == "8x1" else 1,
                                    "nthreads_per_reader": 8 if mode == "8" else 1,
                                    "useful_worker_bound": min(8, (item["bytes"]+block-1)//block) if mode == "8" else 1,
                                    "D_MB_s": format_value(d), "D_AA_pct": percent(spreads["D"]),
                                    "D_AA_pass": passed["D"],
                                    "p50_us": format_value(Fraction(p50,1000) if p50 is not None else None),
                                    "p50_AA_pct": percent(spreads["p50"]) if "p50" in spreads else "",
                                    "p50_AA_pass": passed.get("p50",""), 
                                    "p99_us": format_value(Fraction(p99,1000) if p99 is not None else None),
                                    "p99_AA_pct": percent(spreads["p99"]) if "p99" in spreads else "",
                                    "p99_AA_pass": passed.get("p99",""),
                                    "effective_cpu_cores": format_value(med_a["cpu"]), "receipt": link})
    require(seen_paths == set((work/"attempts").glob("*.jsonl")), "foreign attempt in result set")
    return summary, values, gates, statuses


def comparisons(inputs, values):
    output = []
    for item in inputs:
        for codec in CODECS:
            point = {"input_id": item["id"], "codec": codec}
            for block in BLOCKS:
                suffix = str(block//1024)
                def value(mode, metric):
                    return values[item["id"], codec, block, mode][metric]
                d = value("8", "D")
                parallel = value("8x1","D")
                point[f"single_reader_8_threads_{suffix}_D_MB_s"] = format_value(d)
                point[f"eight_readers_1_thread_{suffix}_D_MB_s"] = format_value(parallel)
                point[f"eight_readers_over_single_reader_{suffix}_D"] = format_value(
                    parallel/d if parallel is not None and d is not None else None)
            for mode in ("8","8x1","1"):
                low, high = (values[item["id"],codec,b,mode]["D"] for b in BLOCKS)
                point[f"mode_{mode}_D_128_over_256"] = format_value(low/high if low is not None and high is not None else None)
            output.append(point)
    return output


def report(summary, compare, gates, status_counts):
    lines = ["# BLOSC-814-6 — independent readers versus internal decoder threads", "",
             "C-Blosc2 v3.10.0, AMD EPYC 4344P, eight physical cores. The same complete chunk (including header) is reused across all three reader arrangements for each input/codec/block cell.",
             "Each reader has a private compressed-input copy, destination buffer and persistent decompression context. Inputs and outputs are resident in RAM; timings include repeated decompression and call timing only. Read-ahead, file-system access, archive creation, allocation, and byte comparisons are outside the measured interval.",
             "Each arm contains five measurements; at least 250 ms warmup and at least 1 s measurement. D = total uncompressed bytes divided by group wall time. For modes 1 and 8x1 each timing iteration samples the first 1000 chunk latencies in total (1000 from one reader, or 125 per independent reader). The reported latency uses the median of the five A-arm nearest-rank percentiles. Mode 8 omits the latency samples.",
             "A/A compares the medians of the two repeated arms using 100·|B/A−1|, with a 3% limit. A missing D is a failed throughput gate; latency is blank whenever its own gate or the throughput gate fails. No comparisons use missing D.",
             "For a 1 MiB chunk at 256 KiB block size, internal parallelism has only four blocks available to eight threads. Effective CPU cores is process CPU time / wall time, median A, and indicates work actually performed.",
             "", "[Passport](passport.json) · [Full CSV](results.csv) · [Comparisons](comparisons.csv) · [Archive manifest](archive-manifest.json) · [A/A gates](gates.json) · [Source links](source-links.md)", "",
             "## Same eight-core CPU budget", "",
             "| Input | Codec | 128 KiB 1×8 D | 128 KiB 8×1 D | 256 KiB 1×8 D | 256 KiB 8×1 D | 8×1 / 1×8 (128) | 8×1 / 1×8 (256) |",
             "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for v in compare:
        cols = [v["input_id"], v["codec"]]
        for b in (128,256):
            cols += [v[f"single_reader_8_threads_{b}_D_MB_s"], v[f"eight_readers_1_thread_{b}_D_MB_s"]]
        cols += [v[f"eight_readers_over_single_reader_{b}_D"] for b in (128,256)]
        lines.append("| " + " | ".join(x or "—" for x in cols) + " |")
    lines += ["", "## All configurations", "",
              "D is decimal MB/s; latency is µs per complete chunk. Mode denotes readers × decoder threads.", "",
              "| Input | Codec | Block KiB | Chunk B | Ratio | Mode | D | p50 | p99 | A/A D % | Effective cores |",
              "| --- | --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |"]
    for r in summary:
        mode = {"1":"1×1","8":"1×8","8x1":"8×1"}[r["mode"]]
        fields = [r["input_id"],r["codec"],r["block_bytes"]//1024,r["stored_bytes"],r["ratio"],mode,
                  r["D_MB_s"],r["p50_us"],r["p99_us"],r["D_AA_pct"],r["effective_cpu_cores"]]
        lines.append("| " + " | ".join(str(x) if x != "" else "—" for x in fields) + " |")
    counts = Counter({m: sum(g["pass"].get(m, False) for g in gates) for m in ("D","p50","p99")})
    lines += ["", "## Controls", "",
              f"Archive identity and deterministic generation: 40/40. All 40 truncated-archive controls rejected. All admitted samples reconstruct byte for byte.",
              f"D A/A {counts['D']}/120; p50 A/A {counts['p50']}/80; p99 A/A {counts['p99']}/80. Throughput and latency claims require their gates.",
              "Timed archive-group attempts: " + ", ".join(f"{key}={value}" for key,value in sorted(status_counts.items()))+".", ""]
    return "\n".join(lines)


def reduce(work, output):
    summary, values, gates, statuses = result_table(work, output)
    require(len(summary) == len(gates) == 120, "unexpected final inventory")
    output.mkdir(parents=True, exist_ok=True)
    compare = comparisons(read_json(work/"inputs.json")["inputs"], values)
    csv_write(output/"results.csv", summary)
    csv_write(output/"comparisons.csv", compare)
    (output/"gates.json").write_text(json.dumps({"gates": gates, "attempt_status_counts": statuses}, indent=2)+"\n",
                                    encoding="utf-8")
    (output/"RESULTS.md").write_text(report(summary, compare, gates, statuses), encoding="utf-8")
    print(f"120 cells; D PASS={sum(g['pass']['D'] for g in gates)}/120; {dict(statuses)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    reduce(args.work.resolve(strict=True),args.output)
