#!/usr/bin/env python3
"""Compare the two preregistered ClickHouse contrasts from summary.json."""

import argparse
import hashlib
import json
from pathlib import Path


BASELINE = (65536, 1048576, 8192)
CO_TUNED = (16384, 65536, 2048)
FIXED = (16384, 65536, 8192)
CODECS = ("LZ4", "ZSTD(1)", "ZSTD(3)")
CODEC_NAMES = {"lz4": "LZ4", "zstd1": "ZSTD(1)", "zstd3": "ZSTD(3)"}
COLUMNS = ("watch_id", "event_time", "url", "resolution_width")
CACHES = ("warm", "cold")
PASSES = ("a", "b")
METRICS = (
    "read_rows",
    "CompressedReadBufferBytes",
    "ReadCompressedBytes",
    "OSReadBytes",
    "CompressedReadBufferBlocks",
    "SelectedMarks",
)


def load_status(directory, override):
    if override is not None:
        return override
    for path in (directory / "controller-exit-code.txt", directory.parent / "full-exit-code.txt"):
        if path.is_file():
            return int(path.read_text().strip())
    return None


def verify_summary(data, directory, controller):
    if data["schema"] != "hw-clickhouse-point-reads/v1":
        raise ValueError("Unexpected summary.json schema")
    reasons = list(data["evidence_errors"])
    passport = data["passport"]
    if not passport:
        reasons.append("Rule 16 passport is missing.")
    else:
        relative = Path(passport["path"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Passport path must be relative to the run directory")
        path = directory / relative
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != passport["sha256"]:
            reasons.append("Rule 16 passport is missing or its SHA-256 differs.")
    if data["minimum_queries_per_pass"] < 1000 or data["aa_threshold_pct"] != 5:
        reasons.append("Summary lacks the preregistered minimum sample count or 5% A/A threshold.")
    if controller is None:
        reasons.append("Controller exit code is missing.")
    elif controller != 0:
        reasons.append(f"Controller exit {controller} failed load or completion admission.")
    return reasons


def index(data):
    indexed = {}
    for case in data["cases"]:
        codec = CODEC_NAMES.get(case["codec"], case["codec"])
        setting = tuple(case[key] for key in ("min_block", "max_block", "index_granularity"))
        for group in case["groups"]:
            key = (codec, setting, group["cache"], group["column"])
            if key in indexed:
                raise ValueError(f"Duplicated comparison group {key}")
            indexed[key] = (case["active_parts"], group)
    return indexed


def cell_pair(indexed, codec, setting, cache, column, global_reasons):
    left = indexed.get((codec, BASELINE, cache, column))
    right = indexed.get((codec, setting, cache, column))
    if not left or not right:
        return None, None, "missing matched case"
    parts_a, base = left
    parts_b, candidate = right
    reason = None
    if global_reasons:
        reason = "run evidence or controller"
    elif parts_a != 1 or parts_b != 1:
        reason = "active parts"
    elif base["key_multiset_sha256"] != candidate["key_multiset_sha256"]:
        reason = "different point keys"
    elif any(group["passes"][p]["n"] < 1000 for group in (base, candidate) for p in PASSES):
        reason = "insufficient point keys"
    elif cache == "cold" and any(
        group["passes"][p]["cold_eviction_confirmed"] != group["passes"][p]["n"]
        for group in (base, candidate) for p in PASSES
    ):
        reason = "cold eviction"
    return base, candidate, reason


def midpoint(group, metric, quantile="p50"):
    a, b = (group["passes"][p]["metrics"][metric][quantile] for p in PASSES)
    return (a + b) / 2


def timing_ratio(base, candidate, metric, quantile, reason):
    if reason:
        return None, reason
    a, b = (group["aa"][metric][quantile]["status"] for group in (base, candidate))
    if a != "PASS" or b != "PASS":
        return None, f"A/A {a}/{b}"
    left = midpoint(base, metric, quantile)
    return (midpoint(candidate, metric, quantile) / left, None) if left > 0 else (None, "zero baseline")


def display_number(value):
    return f"{int(value):,}" if value.is_integer() else f"{value:,.1f}"


def display_pair(left, right):
    return f"{display_number(float(left))} → {display_number(float(right))}"


def display_time(base, candidate, metric, quantile, reason):
    ratio, failure = timing_ratio(base, candidate, metric, quantile, reason)
    if failure:
        return f"INCONCLUSIVE ({failure})"
    values = display_pair(midpoint(base, metric, quantile), midpoint(candidate, metric, quantile))
    return f"{values} ({(ratio - 1) * 100:+.1f}%)"


def contrast(indexed, setting, global_reasons):
    columns = ("Codec", "Projection", "Cache", "Server p50 µs", "Server p99 µs",
               "Client p50 µs", "Client p99 µs", "Rows", "Decoded B", "Compressed B",
               "OS read B", "Blocks", "Marks", "Stored column B")
    lines = ["| " + " | ".join(columns) + " |", "| " + " | ".join(["---"] * len(columns)) + " |"]
    pairs = admitted = p50 = p99 = decoded_lower = 0
    for codec in CODECS:
        for column in COLUMNS:
            for cache in CACHES:
                base, candidate, reason = cell_pair(indexed, codec, setting, cache, column, global_reasons)
                pairs += 1
                p50 += timing_ratio(base, candidate, "server_us", "p50", reason)[0] is not None
                p99 += timing_ratio(base, candidate, "server_us", "p99", reason)[0] is not None
                admitted += reason is None
                cells = [codec, column, cache]
                cells += [display_time(base, candidate, metric, q, reason)
                          for metric in ("server_us", "client_us") for q in ("p50", "p99")]
                if base and candidate:
                    cells += [display_pair(midpoint(base, metric), midpoint(candidate, metric)) for metric in METRICS]
                    cells.append(display_pair(base["data_compressed_bytes"], candidate["data_compressed_bytes"]))
                    decoded_lower += reason is None and (
                        midpoint(candidate, "CompressedReadBufferBytes") < midpoint(base, "CompressedReadBufferBytes")
                    )
                else:
                    cells += ["—"] * (len(METRICS) + 1)
                lines.append("| " + " | ".join(cells) + " |")
    decoded = (f"Decoded bytes fell in {decoded_lower}/{admitted} admitted cells."
               if admitted else "No decoded-byte comparisons were admitted.")
    coverage = (
        f"Evidence admitted in {admitted}/{pairs} cells. Server timing admitted in {p50}/{pairs} cells "
        f"at p50 and {p99}/{pairs} at p99. {decoded}"
    )
    return [coverage, "", *lines, ""]


def verdict(title, ratio, expected, reason=None):
    if reason or ratio is None:
        return f"- {title} — INCONCLUSIVE ({reason or 'zero baseline'})."
    state = "PASS" if expected(ratio) else "FAIL"
    return f"- {title} — {state}. Candidate is {ratio:.4f}× baseline."


def predictions(indexed, reasons):
    lines = []
    for cache in CACHES:
        for setting, title, expected in (
            (CO_TUNED, "Decoded bytes at 2048 at most half baseline (75% forecast)", lambda v: v <= 0.5),
            (FIXED, "Decoded bytes at fixed 8192 improve by less than 20% (75% forecast)", lambda v: v > 0.8),
        ):
            base, candidate, problem = cell_pair(indexed, "ZSTD(1)", setting, cache, "watch_id", reasons)
            ratio = None if problem else (
                midpoint(candidate, "CompressedReadBufferBytes") / midpoint(base, "CompressedReadBufferBytes")
            )
            lines.append(verdict(f"{title}, {cache}", ratio, expected, problem))
    base, candidate, problem = cell_pair(indexed, "ZSTD(1)", CO_TUNED, "warm", "watch_id", reasons)
    ratio, timing_problem = timing_ratio(base, candidate, "server_us", "p50", problem)
    lines.append(verdict("Warm server p50 improves by at least 10% (55% forecast)", ratio,
                         lambda v: v <= 0.9, timing_problem))
    baseline_bytes = base["data_compressed_bytes"] if base else 0
    stored_ratio = None if problem or not baseline_bytes else candidate["data_compressed_bytes"] / baseline_bytes
    lines.append(verdict("Stored UInt64 bytes increase by at most 8% (70% forecast)", stored_ratio,
                         lambda v: v <= 1.08, problem))
    return lines


def render(data, indexed, controller, reasons):
    lines = ["# ClickHouse point-read comparisons", ""]
    if data["passport"]:
        passport = data["passport"]
        lines += [f"[Rule 16 passport]({passport['path']}) · SHA-256 `{passport['sha256']}`", ""]
    lines += [
        "Each arrow runs from the 64/1024 KiB, 8192-row baseline to the 16/64 KiB candidate. "
        "Read metrics show the midpoint of the two per-pass medians. "
        "Each timing quantile requires A/A PASS independently in both cells. "
        "Physical counts shown for an inconclusive comparison are diagnostic.",
        "The point-read gate checks one active part, the same keys, and confirmed eviction for cold reads. "
        "Decoded, compressed and OS read bytes are separate query-wide counters. "
        "[Per-pass evidence and A/A](RESULTS.md) · [Machine-readable summary](summary.json)",
        "",
        f"Controller exit {controller if controller is not None else 'unknown'}.",
        "",
    ]
    if reasons:
        lines += ["## Overall admission INCONCLUSIVE", "", *(f"- {reason}" for reason in reasons), ""]
    lines += ["## ZSTD(1) WatchID forecasts", "", *predictions(indexed, reasons), ""]
    lines += ["## Blocks and granularity co-tuned to 2048", "", *contrast(indexed, CO_TUNED, reasons)]
    lines += ["## Block limits changed at fixed granularity 8192", "", *contrast(indexed, FIXED, reasons)]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_directory", type=Path)
    parser.add_argument("--controller-exit-code", type=int)
    args = parser.parse_args()
    directory = args.run_directory
    controller = load_status(directory, args.controller_exit_code)
    data = json.loads((directory / "summary.json").read_text(encoding="utf-8-sig"))
    reasons = verify_summary(data, directory, controller)
    output = directory / "KEY-RESULTS.md"
    output.write_text(render(data, index(data), controller, reasons), encoding="utf-8")
    print(f"Wrote {output.name} under the run directory")


if __name__ == "__main__":
    main()
