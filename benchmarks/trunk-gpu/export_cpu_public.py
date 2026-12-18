#!/usr/bin/env python3
"""Export numeric CPU evidence and the hardware passport without private host metadata."""

import argparse
import hashlib
import json
from pathlib import Path
import re


STATE_FIELDS = ("begin", "end")
HOST_FIELDS = {"Architecture", "CPU(s)", "Vendor ID", "Model name", "Thread(s) per core", "Core(s) per socket", "Socket(s)",
               "L1d cache", "L1i cache", "L2 cache", "L3 cache", "NUMA node(s)", "Virtualization type"}
PASSPORT_FIELDS = ("type", "input_bytes", "input_sha256", "stage", "available_cpus", "cpu_capacity", "requested_threads",
                   "selected_cells", "unsupported_full_t16", "harness_source_sha256", "archive_metadata", "config")
FULL_FIELDS = ("type", "codec", "threads", "pinned_cpus", "output_sha256", "archive_sha256", "order", "samples", "aa_percent",
               "aa_limit", "aa_pass", "load_pass", "median_decode_ns")
SECTION_FIELDS = ("type", "codec", "length", "pinned_cpus", "output_sha256", "trace_sha256", "requests", "archive_sha256", "order",
                  "samples_ns", "aa_p50_percent", "aa_p99_percent", "aa_limit", "aa_p50_pass", "aa_p99_pass", "load_pass", "p50_ns", "p99_ns")


def fields(source, selected):
    return {key: source[key] for key in selected if key in source}


def load_public(source):
    return {**fields(source, ("kernel", "governors")),
            "utc": source["utc"], "loadavg": " ".join(source["loadavg"].split()[:3]), "nproc": source["nproc"],
            "concurrent_cpu_gt10": [{"cpu_percent": item["cpu_percent"]} for item in source.get("concurrent_cpu_gt10", [])]}


def build_passport(lines):
    output = []
    for line in lines:
        match = re.fullmatch(r"([0-9a-f]{64})\s+(.+)", line)
        if match:
            output.append(match[1] + "  " + Path(match[2]).name)
        elif not re.search(r"[/\\]|\b(?:HOME|TOKEN|PASSWORD|SECRET|KEY)=", line, re.I):
            output.append(line)
    return output


def export(source, output):
    contents = source.read_bytes()
    rows = [json.loads(line) for line in contents.splitlines()]
    if not rows or rows[0]["type"] != "passport" or rows[-1]["type"] != "complete":
        raise ValueError("a complete CPU receipt is required")
    sanitized = []
    for row in rows:
        kind = row["type"]
        if kind == "passport":
            current = fields(row, PASSPORT_FIELDS)
            current["build"] = build_passport(row["build"])
            current["host"] = [line for line in row["host"] if line.partition(":")[0].strip() in HOST_FIELDS]
            current["original_receipt_sha256"] = hashlib.sha256(contents).hexdigest()
        elif kind == "full":
            current = fields(row, FULL_FIELDS)
        elif kind == "section":
            current = fields(row, SECTION_FIELDS)
        elif kind == "complete":
            current = {"type": kind}
        else:
            raise ValueError(f"unknown CPU record type: {kind}")
        for key in STATE_FIELDS:
            if key in row:
                if rows[0]["stage"] == "time" and "concurrent_cpu_gt10" not in row[key]:
                    raise ValueError("timed CPU record lacks boundary process data")
                current[key] = load_public(row[key])
        sanitized.append(current)
    with output.open("w", encoding="utf-8", newline="\n") as fh:
        for row in sanitized:
            print(json.dumps(row, separators=(",", ":"), ensure_ascii=True), file=fh)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    export(args.source, args.output)


if __name__ == "__main__":
    main()
