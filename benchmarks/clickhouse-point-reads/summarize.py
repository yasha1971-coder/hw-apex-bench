#!/usr/bin/env python3
"""Join ClickHouse point requests to query logs and summarize paired A/A runs."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
from statistics import median
import sys


TIMING_METRICS = ("client_us", "server_us", "query_duration_ms")
PROFILE_EVENTS = (
    "CompressedReadBufferBytes",
    "ReadCompressedBytes",
    "CompressedReadBufferBlocks",
    "SelectedMarks",
    "SelectedParts",
)
READ_METRICS = ("read_rows", "read_bytes", *PROFILE_EVENTS, "OSReadBytes")
PASSES = ("a", "b")


def json_lines(path):
    with path.open(encoding="utf-8-sig") as source:
        for line_number, line in enumerate(source, 1):
            if not line.strip():
                continue
            row = json.loads(line)
            if not isinstance(row, dict):
                raise ValueError(f"{path}:{line_number}: expected a JSON object")
            yield row


def uint(value, label):
    # ClickHouse JSONEachRow can encode UInt64 as a decimal string.
    if isinstance(value, str) and value.isascii() and value.isdecimal():
        value = int(value)
    if type(value) is not int or value < 0:
        raise ValueError(f"{label}: expected a nonnegative integer")
    return value


def timing(value, label):
    if isinstance(value, str):
        value = float(value)
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError(f"{label}: expected a finite nonnegative duration")
    return value


def label(value, field):
    if not isinstance(value, str) or not value:
        raise ValueError(f"{field}: expected a nonempty string")
    return value


def index_rows(path, field):
    indexed = {}
    for row in json_lines(path):
        key = label(row[field], field)
        if key in indexed:
            raise ValueError(f"{path.name}: duplicate {field} {key}")
        indexed[key] = row
    return indexed


def checksum(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def summarize(values):
    ordered = sorted(values)
    return {
        "min": ordered[0],
        "p50": median(ordered),
        "p99": ordered[math.ceil(0.99 * len(ordered)) - 1],
        "max": ordered[-1],
    }


def aa(left, right, threshold):
    if not (left or right):
        return {"delta_pct": None, "status": "BELOW_RESOLUTION"}
    delta = abs(left - right) / ((left + right) / 2) * 100
    return {"delta_pct": delta, "status": "PASS" if delta <= threshold else "FAIL"}


def effective_case(path):
    case = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(case, dict):
        raise ValueError("case.json: expected a JSON object")
    parts = case["active_parts"]
    metadata = {
        "codec": label(case["codec"], "codec"),
        "min_block": uint(case["min_block"], "min_block"),
        "max_block": uint(case["max_block"], "max_block"),
        "index_granularity": uint(case["index_granularity"], "index_granularity"),
        "active_parts": len(parts) if isinstance(parts, list) else uint(parts, "active_parts"),
    }
    if not 0 < metadata["min_block"] <= metadata["max_block"]:
        raise ValueError("case.json: invalid compression block limits")
    if not metadata["index_granularity"] or metadata["active_parts"] != 1:
        raise ValueError("case.json: expected positive granularity and one active part")
    return metadata


def read_measurement(request, query):
    key = request["query_id"]
    if uint(query.get("result_rows", 1), f"{key}.result_rows") != 1:
        raise ValueError(f"{key}: the point query returned more or less than one row")
    profile = query["ProfileEvents"]
    if not isinstance(profile, dict):
        raise ValueError(f"{key}: ProfileEvents must be a map")
    point = {
        "key": uint(request["key"], f"{key}.key"),
        "client_us": timing(request["client_us"], f"{key}.client_us"),
        "server_us": timing(query["server_us"], f"{key}.server_us"),
        "query_duration_ms": uint(query["query_duration_ms"], f"{key}.query_duration_ms"),
        "read_rows": uint(query["read_rows"], f"{key}.read_rows"),
        "read_bytes": uint(query["read_bytes"], f"{key}.read_bytes"),
        "OSReadBytes": uint(profile.get("OSReadBytes", 0), f"{key}.OSReadBytes"),
    }
    point.update({name: uint(profile[name], f"{key}.{name}") for name in PROFILE_EVENTS})
    if point["SelectedParts"] != 1 or any(not point[event] for event in PROFILE_EVENTS):
        raise ValueError(f"{key}: expected one selected part, marks and compressed data reads")
    if not point["read_rows"] or not point["read_bytes"]:
        raise ValueError(f"{key}: point query did not read data")
    if "cold_evicted" in request:
        if type(request["cold_evicted"]) is not bool:
            raise ValueError(f"{key}: cold_evicted must be boolean")
        point["cold_evicted"] = request["cold_evicted"]
    return point


def summarize_group(cache, column, runs, compressed, threshold, minimum):
    keys = {}
    split = {}
    for phase in PASSES:
        data = runs.get(phase, ())
        if len(data) < minimum:
            raise ValueError(f"{cache}/{column}/{phase}: {len(data)} requests, need {minimum}")
        keys[phase] = Counter(row["key"] for row in data)
        split[phase] = {
            "n": len(data),
            "metrics": {
                name: summarize([row[name] for row in data])
                for name in (*TIMING_METRICS, *READ_METRICS)
            },
            "marks": dict(sorted(Counter(row["SelectedMarks"] for row in data).items())),
            "cold_eviction_reported": sum("cold_evicted" in row for row in data),
            "cold_eviction_confirmed": sum(row.get("cold_evicted", False) for row in data),
        }
    if keys["a"] != keys["b"]:
        raise ValueError(f"{cache}/{column}: A/A runs use different point keys or multiplicities")
    # A deliberate ordering change between passes is allowed. Hash the multiset.
    cohort = hashlib.sha256(
        json.dumps(sorted(keys["a"].items()), separators=(",", ":")).encode()
    ).hexdigest()
    checks = {
        metric: {
            quantile: aa(
                split["a"]["metrics"][metric][quantile],
                split["b"]["metrics"][metric][quantile],
                threshold,
            )
            for quantile in ("p50", "p99")
        }
        for metric in TIMING_METRICS
    }
    return {
        "cache": cache,
        "column": column,
        "data_compressed_bytes": compressed,
        "key_multiset_sha256": cohort,
        "passes": split,
        "aa": checks,
    }


def analyze_case(directory, root, threshold, minimum):
    paths = {name: directory / name for name in ("case.json", "columns.jsonl", "requests.jsonl", "query_log.jsonl")}
    metadata = effective_case(paths["case.json"])
    columns = index_rows(paths["columns.jsonl"], "name")
    requests = index_rows(paths["requests.jsonl"], "query_id")
    logs = index_rows(paths["query_log.jsonl"], "query_id")
    if not requests or requests.keys() != logs.keys():
        missing = sorted(requests.keys() - logs.keys())[:5]
        extra = sorted(logs.keys() - requests.keys())[:5]
        raise ValueError(f"request/query log ID mismatch. Samples of missing IDs {missing} and extra IDs {extra}")
    groups = defaultdict(lambda: defaultdict(list))
    for query_id, request in requests.items():
        cache, column, phase = request["cache"], request["column"], request["pass"]
        if cache not in ("warm", "cold") or column not in columns or phase not in PASSES:
            raise ValueError(f"{query_id}: invalid cache, column or A/A pass")
        groups[cache, column][phase].append(read_measurement(request, logs[query_id]))
    return {
        "directory": directory.relative_to(root).as_posix(),
        **metadata,
        "evidence": [
            {"path": path.relative_to(root).as_posix(), "sha256": checksum(path)}
            for path in paths.values()
        ],
        "groups": [
            summarize_group(cache, column, runs, uint(columns[column]["data_compressed_bytes"], column),
                            threshold, minimum)
            for (cache, column), runs in sorted(groups.items())
        ],
    }


def discover(root):
    base = root / "cases" if (root / "cases").is_dir() else root
    return sorted(path.parent for path in base.glob("*/case.json"))


def run(root, threshold, minimum, passport_arg):
    options = (root / "passport.json", root / "PASSPORT.md", root / "passport.md", root / "passport.txt")
    passport = root / passport_arg if passport_arg else next((path for path in options if path.is_file()), None)
    dirs = discover(root)
    result = {
        "schema": "hw-clickhouse-point-reads/v1",
        "passport": None,
        "aa_threshold_pct": threshold,
        "minimum_queries_per_pass": minimum,
        "quantiles": {"p50": "median", "p99": "nearest rank"},
        "cases": [],
        "evidence_errors": [],
    }
    if passport and passport.is_file():
        result["passport"] = {"path": passport.relative_to(root).as_posix(), "sha256": checksum(passport)}
    else:
        result["evidence_errors"].append("Rule 16 passport not found. The output is diagnostic.")
    if not dirs:
        result["evidence_errors"].append("No case directories with case.json were found.")
    identities = set()
    cohorts = defaultdict(set)
    for directory in dirs:
        try:
            case = analyze_case(directory, root, threshold, minimum)
            identity = tuple(case[name] for name in ("codec", "min_block", "max_block", "index_granularity"))
            if identity in identities:
                raise ValueError(f"duplicate compression/index case {identity}")
            identities.add(identity)
            for group in case["groups"]:
                cohorts[group["cache"], group["column"]].add(group["key_multiset_sha256"])
            result["cases"].append(case)
        except (OSError, ValueError, TypeError, KeyError) as error:
            result["evidence_errors"].append(f"{directory.relative_to(root)}: {error}")
    for (cache, column), digests in sorted(cohorts.items()):
        if len(digests) != 1:
            result["evidence_errors"].append(f"{cache}/{column}: point keys differ between cases.")
    return result


def pair(group, metric, quantile):
    checks = group["aa"][metric][quantile]
    a, b = (group["passes"][phase]["metrics"][metric][quantile] for phase in PASSES)
    delta = checks["delta_pct"]
    verdict = checks["status"] if delta is None else f"{checks['status']} {delta:.2f}%"
    return f"{a} / {b} ({verdict})"


def read_pair(group, metric):
    a, b = (group["passes"][phase]["metrics"][metric]["p50"] for phase in PASSES)
    return f"{a} / {b}"


def markdown(result):
    passport = result["passport"]
    lines = ["# ClickHouse point reads", ""]
    if passport:
        lines += [f"[Rule 16 passport]({passport['path']}) · SHA-256 `{passport['sha256']}`", ""]
    lines += [
        "Paired A/A values are shown as A / B. The percentage is the absolute difference divided "
        f"by the midpoint. The threshold is {result['aa_threshold_pct']:g}% at each quantile.",
        "Server milliseconds are the integer ClickHouse query log field. Both zero is below its resolution. "
        "Use the higher-resolution server and client clocks when their A/A passes.",
        "Cold eviction confirmation is shown as successful requests / all requests, per pass. "
        "Cold-labelled results without full confirmation are diagnostic.",
        "",
    ]
    if result["evidence_errors"]:
        lines += ["## Evidence errors", "", *(f"- {error}" for error in result["evidence_errors"]), ""]
    for case in result["cases"]:
        codec = case["codec"]
        lower = case["min_block"] / 1024
        upper = case["max_block"] / 1024
        lines += [
            f"## {codec} · {lower:g}/{upper:g} KiB · {case['index_granularity']} rows per mark",
            "",
            f"[Case metadata and raw receipts]({case['directory']}/) · {case['active_parts']} active part",
            "",
            "| Cache | Column | N A/B | Evicted A and B | Column bytes | Server µs p50 | Server µs p99 | Client µs p50 | Client µs p99 | CH ms p50 | CH ms p99 |",
            "| --- | --- | ---: | --- | ---: | --- | --- | --- | --- | --- | --- |",
        ]
        for group in case["groups"]:
            runs = [group["passes"][phase] for phase in PASSES]
            count = "/".join(str(arm["n"]) for arm in runs)
            evicted = " · ".join(
                f"{arm['cold_eviction_confirmed']}/{arm['n']}" if arm["cold_eviction_reported"] else "unknown"
                for arm in runs
            ) if group["cache"] == "cold" else "—"
            cells = [group["cache"], group["column"], count, evicted, str(group["data_compressed_bytes"])]
            cells.extend(pair(group, metric, p) for metric in ("server_us", "client_us", "query_duration_ms")
                         for p in ("p50", "p99"))
            lines.append("| " + " | ".join(cells) + " |")
        lines += [
            "",
            "| Cache | Column | Read rows | Logical bytes | Decompressed bytes | Compressed bytes | Blocks | Marks | Parts | OS read bytes |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
        for group in case["groups"]:
            cells = [group["cache"], group["column"], *(read_pair(group, metric) for metric in READ_METRICS)]
            lines.append("| " + " | ".join(cells) + " |")
        lines.append("")
    lines += [
        "Read metrics show a separate p50 for each pass. Full distributions, including mark counts "
        "and all event quantiles, are in [summary.json](summary.json).",
        "",
    ]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_root", type=Path)
    parser.add_argument("--passport", type=Path, help="Rule 16 passport path relative to run_root")
    parser.add_argument("--aa-threshold-pct", type=float, default=5.0)
    parser.add_argument("--min-requests", type=int, default=1000)
    args = parser.parse_args()
    if not args.run_root.is_dir() or args.min_requests < 1:
        parser.error("existing run directory and positive minimum required")
    if not math.isfinite(args.aa_threshold_pct) or args.aa_threshold_pct < 0:
        parser.error("A/A threshold must be finite and nonnegative")
    if args.passport and (args.passport.is_absolute() or ".." in args.passport.parts):
        parser.error("passport must be within the run directory")
    result = run(args.run_root, args.aa_threshold_pct, args.min_requests, args.passport)
    (args.run_root / "summary.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    (args.run_root / "RESULTS.md").write_text(markdown(result), encoding="utf-8")
    if result["evidence_errors"]:
        for error in result["evidence_errors"]:
            print(error, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
