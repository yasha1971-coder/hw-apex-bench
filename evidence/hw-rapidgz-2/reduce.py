#!/usr/bin/env python3
"""Verify HW-RAPIDGZ-2 receipts offline and publish only admitted timing metrics."""
import argparse
import csv
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import median
import sys


PAIRS = ("pread-1", "pread-default", "bytesio-1", "bytesio-default", "native-pread-1")
METRICS = ("p50", "p99")
ABI = ("H", "R", "R", "H")
IDENTITIES = ("manifest_sha256", "bench_sha256")
RAW, ARCHIVE, GZI, DERIVED = 253935557, 82264992, 247976, 247992
PINNED = {
    "raw_path": (RAW, "04ee6db2e94ccc4daddc168453189d8c17a01454ba67ac0443a73a0401408ee0"),
    "archive_path": (ARCHIVE, "046e714000dbce0611bbefbd1fbe70ab0b95c10e537abc0365328d2ab51ace5f"),
    "gzi_path": (GZI, "eb1fe3d4904a51320583be4b247cbfcb6da20b6196b4cb8b70ed4326d99d1ac6"),
    "derived_gzi_path": (DERIVED, "f8bcef681e0669080620e11ba8d6f5d0359878e475c37fa5891d0e36badaf17e"),
    "region_time_path": (4128520, "4157fed3edf4ebfad8e10a76b0055d53ec5e53abc5bc0e54437b9301dccd8b02"),
    "offsets_path": (9520, "df204b4863f3373bc84b6522fa6fb5652d58036630ee33535e42f8e176e26cc2"),
    "native_index_path": (85625, "bd6be2edfd07f3a88064a279340abb5d858329542ad755a59dc0e7d64327e7aa"),
}
EXTENSION = "ba30f98020d63de5eb29b2c77baf0d93ad0e23f5decdecd455b84a05390fc419"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def dump_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_boundary(edge, pinned):
    require(isinstance(edge, dict), "missing timing boundary")
    require(type(edge["load1"]) in (int, float) and math.isfinite(edge["load1"]) and edge["load1"] >= 0,
            "invalid load1")
    if pinned:
        require(edge["affinity"] == [2] and edge["nproc"] == 1, "timing affinity differs")


def quantiles(values):
    require(len(values) == 1000 and all(type(value) is int and value > 0 for value in values),
            "expected 1000 strictly positive integer ns samples")
    ordered = sorted(values)
    return {"p50": Fraction(ordered[499] + ordered[500], 2), "p99": Fraction(ordered[989])}


def compute_gates(rounds):
    expected_order = [(cycle, position, reader) for cycle in range(1, 6)
                      for position, reader in enumerate(ABI, 1)]
    require([(r["cycle"], r["position"], r["reader"]) for r in rounds] == expected_order,
            "ABBA order differs")
    reduced = []
    for r in rounds:
        if r["reader"] == "R":
            require(type(r["index_import_ns"]) is int and r["index_import_ns"] >= 0, "missing rapidgzip import time")
            require(type(r["warm_queries"]) is int and r["warm_queries"] >= 1000 and r["warm_queries"] % 1000 == 0,
                    "incomplete rapidgzip warm trace")
            require(type(r["warm_elapsed_ns"]) is int and r["warm_elapsed_ns"] >= 250000000,
                    "insufficient rapidgzip warm-up")
        else:
            require(all(r[k] is None for k in ("index_import_ns", "warm_queries", "warm_elapsed_ns")),
                    "unexpected HTSlib metadata")
        reduced.append((r, quantiles(r["request_ns"])))
    gate = {}
    exact = {}
    for metric in METRICS:
        entry = {}
        exact[metric] = {}
        for reader, positions in (("H", (1, 4)), ("R", (2, 3))):
            arms = [median(q[metric] for r, q in reduced if r["position"] == p) for p in positions]
            merged = median(q[metric] for r, q in reduced if r["reader"] == reader)
            gap = 2 * abs(arms[0] - arms[1]) / (arms[0] + arms[1])
            entry.update({f"{reader}_medians_ns": [float(x) for x in arms],
                          f"{reader}_gap_pct": float(100 * gap),
                          f"{reader}_pass": gap <= Fraction(3, 100),
                          f"{reader}_ns": float(merged)})
            exact[metric][reader] = merged
        entry["pass"] = entry["H_pass"] and entry["R_pass"]
        gate[metric] = entry
    return gate, exact


def verify_structure(s, passport):
    require(s["rapidgzip_version"] == "0.16.2" and s["rapidgzip_extension_sha256"] == EXTENSION,
            "rapidgzip pin differs")
    require(s["cpu_affinity"] == [2] and s["tmpfs"] is True, "structural CPU/RAM setting differs")
    require((s["raw_bytes"], s["physical_data_members"], s["empty_terminal_at"], s["original_gzi_entries"],
             s["expected_rapidgzip_points"]) == (RAW, 15499, ARCHIVE - 28, 15498, 15500),
            "structural BGZF geometry differs")
    require(s["original_gzi_import"] == {"points": 15499, "missing_points": 1,
                                         "missing_raw_offsets": [253919232], "max_raw_gap": 32709},
            "original GZI result differs")
    restored = {"bytes": RAW, "sha256": PINNED["raw_path"][1], "byte_equal": True}
    require(set(s["primary"]) == set(PAIRS[:4]), "primary structural modes differ")
    for pair in PAIRS[:4]:
        mode = s["primary"][pair]
        require(mode["geometry"] == {"points": 15500, "missing_points": 0, "missing_raw_offsets": [],
                                     "max_raw_gap": 16384} and mode["restore"] == restored,
                f"full checkpoint/restoration gate differs: {pair}")
    exports = s["primary"]["pread-1"]["export_after_import"]
    for fmt in ("indexed_gzip", "gztool"):
        require(exports[fmt]["success"] is False and "32 KiB" in exports[fmt]["error"],
                f"imported GZI export result differs: {fmt}")
    expected = {"16384": (4755, 10745, 1425408, 85625, 114136),
                "8192": (7164, 8336, 720896, 128987, 171952)}
    for chunk, (points, missing, gap, idx, gztool) in expected.items():
        mode = s["native"][chunk]
        require((mode["points"], mode["missing_points"], mode["max_raw_gap"]) == (points, missing, gap),
                f"native geometry differs: {chunk}")
        for fmt, size in (("indexed_gzip", idx), ("gztool", gztool)):
            item = mode[fmt]
            require(item["bytes"] == size and item["roundtrip_geometry_equal"] is True and
                    re.fullmatch(r"[a-f0-9]{64}", item["sha256"]), f"native index differs: {chunk}/{fmt}")
    require(s["native"]["16384"]["indexed_gzip"]["restore"] == restored and
            s["native"]["16384"]["indexed_gzip"]["sha256"] == PINNED["native_index_path"][1],
            "native index SHA/restoration differs")
    if passport and "files" in passport:
        files = passport["files"]
        for name, (size, digest) in PINNED.items():
            require((files[name]["bytes"], files[name]["sha256"]) == (size, digest),
                    f"public fixture passport differs: {name}")


def accepted_metric(gate):
    return {"pass": gate["pass"], "H_ns": gate["H_ns"] if gate["pass"] else None,
            "R_ns": gate["R_ns"] if gate["pass"] else None,
            "H_gap_pct": gate["H_gap_pct"], "R_gap_pct": gate["R_gap_pct"]}


def validate_attempt(row):
    require(row["status"] in ("WAIT", "LOADED", "CLEAN"), "ERROR or unknown receipt status")
    require(row["error"] is None, "attempt contains an error")
    timed = row["status"] in ("CLEAN", "LOADED")
    for boundary_name in ("start", "end"):
        validate_boundary(row[boundary_name], timed)
    if not timed:
        require(row["rounds"] == [] and row["gates"] is None, "WAIT contains timing")
        require(row.get("reason") == "bench-lock wait timeout" or row["start"]["load1"] > 1,
                "WAIT has no admission failure")
        return None
    pair = row["pair"]
    require(row["index"] == ("native-indexed-gzip" if pair == PAIRS[-1] else "derived-gzi"),
            "wrong index in receipt")
    require(row["io_method"] == ("LOCKED_READ_AND_SEEK" if pair.startswith("bytesio-") else "PREAD-default")
            and row["parallelization"] == (1 if pair.endswith("-1") else "omitted-default")
            and row["effective_available_cores"] == 1, "wrong reader setting")
    require(row["start"]["load1"] <= 1, "timed attempt started above load limit")
    require((row["end"]["load1"] <= 1) == (row["status"] == "CLEAN"), "load classification differs")
    gate, exact = compute_gates(row["rounds"])
    require(row["gates"] == gate, "stored gates differ from independent calculation")
    return exact


def audit(run, passport):
    accepted = load_json(run / "accepted.json")
    identity = {key: accepted[key] for key in IDENTITIES}
    require(all(re.fullmatch(r"[a-f0-9]{64}", v) for v in identity.values()), "invalid SHA identity")
    for key, filename in (("bench_sha256", "bench.py"), ("manifest_sha256", "manifest.json")):
        path = run / filename
        if not path.exists() and filename == "bench.py":
            path = Path(__file__).with_name(filename)
        if path.exists():
            require(sha256(path) == identity[key], f"{filename} hash differs")
        if passport and key in passport:
            require(passport[key] == identity[key], f"passport hash differs: {key}")
    by_pair = {pair: [] for pair in PAIRS}
    for line, raw in enumerate((run / "raw.jsonl").read_text(encoding="utf-8").splitlines(), 1):
        row = json.loads(raw)
        require(row["pair"] in by_pair and all(row[k] == v for k, v in identity.items()),
                f"invalid identity or pair at raw line {line}")
        own = by_pair[row["pair"]]
        require(type(row["attempt"]) is int and row["attempt"] == len(own) + 1,
                f"attempt sequence differs at raw line {line}")
        require(not own or not own[-1]["terminal"], f"extra attempt after stop at raw line {line}")
        exact = validate_attempt(row)
        clean = [a["row"] for a in own if a["row"]["status"] == "CLEAN"]
        loaded = sum(a["row"]["status"] == "LOADED" for a in own)
        if row["status"] == "CLEAN":
            clean.append(row)
        if row["status"] == "LOADED":
            loaded += 1
        terminal = (loaded >= 3 or len(clean) >= 2 or
                    (bool(clean) and all(g["pass"] for g in clean[-1]["gates"].values())))
        own.append({"line": line, "row": row, "exact": exact, "terminal": terminal})

    independent = {}
    selected = {}
    gates = {}
    for pair, own in by_pair.items():
        counts = {s: sum(a["row"]["status"] == s for a in own) for s in ("CLEAN", "LOADED", "WAIT")}
        clean = [a for a in own if a["row"]["status"] == "CLEAN"]
        final = clean[-1] if clean and own[-1]["terminal"] else None
        if final:
            row = final["row"]
            metrics = {m: accepted_metric(row["gates"][m]) for m in METRICS}
            n = sum(g["pass"] for g in metrics.values())
            status = "PASS" if n == 2 else "PARTIAL" if n else "WITHHELD"
            independent[pair] = {"attempt": row["attempt"], "status": status, "counts": counts, "metrics": metrics}
        else:
            independent[pair] = {"attempt": None, "status": "WITHHELD" if counts["LOADED"] >= 3 else "PENDING",
                                 "counts": counts, "metrics": {}}
        selected[pair] = final
        gates[pair] = {"selection": independent[pair], "source_line": final["line"] if final else None,
                       "attempts": [{"line": a["line"], "attempt": a["row"]["attempt"], "status": a["row"]["status"],
                                     "load1": [a["row"]["start"]["load1"], a["row"]["end"]["load1"]],
                                     "A/A": {m: {k: g[k] for k in ("pass", "H_gap_pct", "R_gap_pct")}
                                             for m, g in (a["row"]["gates"] or {}).items()}}
                                    for a in own]}
    require(accepted == {**identity, "pairs": independent}, "accepted.json disagrees with independent selection")
    require(all(item["status"] != "PENDING" for item in independent.values()), "pending pair, no final report")
    return {**identity, "pairs": gates}, independent, selected


def exact_metric(pair, metric, independent, selected):
    if not independent[pair]["metrics"].get(metric, {}).get("pass"):
        return None
    return selected[pair]["exact"][metric]


def format_us(value):
    return "withheld" if value is None else f"{float(value / 1000):.3f}"


def latency(pair, metric, reader, independent, selected):
    exact = exact_metric(pair, metric, independent, selected)
    return exact[reader] if exact else None


def selected_import(pair, independent, selected):
    if independent[pair]["status"] not in ("PASS", "PARTIAL"):
        return None
    return median(Fraction(r["index_import_ns"]) for r in selected[pair]["row"]["rounds"] if r["reader"] == "R")


def result_rows(independent, selected, structural):
    rows = []
    for pair in PAIRS:
        native = pair == PAIRS[-1]
        index_bytes = structural["native"]["16384"]["indexed_gzip"]["bytes"] if native else DERIVED
        row = {"pair": pair, "status": independent[pair]["status"],
               "attempt": independent[pair]["attempt"], "raw_line": selected[pair]["line"] if selected[pair] else None,
               "effective_cores": 1, "htslib_index_bytes": GZI, "rapidgzip_index_bytes": index_bytes,
               "htslib_total_bytes": ARCHIVE + GZI, "rapidgzip_total_bytes": ARCHIVE + index_bytes,
               "rapidgzip_points": 4755 if native else 15500}
        for metric in METRICS:
            for reader, name in (("H", "htslib"), ("R", "rapidgzip")):
                v = latency(pair, metric, reader, independent, selected)
                row[f"{name}_{metric}_ns"] = str(float(v)) if v is not None else None
        v = selected_import(pair, independent, selected)
        row["rapidgzip_index_import_median_ns"] = str(float(v)) if v is not None else None
        rows.append(row)
    return rows


def forecast_results(independent, selected, structural):
    primary = exact_metric("pread-1", "p50", independent, selected)
    p99 = exact_metric("pread-1", "p99", independent, selected)
    bytesio = exact_metric("bytesio-1", "p50", independent, selected)
    native_index = structural["native"]["16384"]["indexed_gzip"]["bytes"]
    forecasts = [
        ("70%", "Primary PREAD/1 p50 in 20–100 µs", None if not primary else 20000 <= primary["R"] <= 100000),
        ("65%", "Primary PREAD/1 p99 in 40–200 µs", None if not p99 else 40000 <= p99["R"] <= 200000),
        ("60%", "Primary PREAD/1 p50 ≤2× matched HTSlib", None if not primary else primary["R"] <= 2 * primary["H"]),
        ("70%", "BytesIO/1 vs PREAD/1 relative p50 difference <10%",
         None if not primary or not bytesio else abs(bytesio["R"] - primary["R"]) < primary["R"] / 10),
        ("80%", "Native BGZF compact index <2% of archive bytes", native_index * 100 < 2 * ARCHIVE),
    ]
    return [f"| {probability} | {prediction} | {'INCONCLUSIVE' if hit is None else 'HIT' if hit else 'MISS'} |"
            for probability, prediction, hit in forecasts]


def render_report(rows, independent, selected, structural):
    header = ("| Mode | Effective cores | HTSlib p50 (µs) | rapidgzip p50 (µs) | HTSlib p99 (µs) | rapidgzip p99 (µs) | "
              "rapidgzip index import (µs) | rapidgzip index (B) | rapidgzip archive+index (B) | Gate | Receipt |")
    separator = "|" + "---|" * 11
    lines = [
        "# HW-RAPIDGZ-2 results", "",
        "Same chr1 BGZF archive and frozen 1,000-query trace as "
        "[HW-RAPIDGZ-1](https://github.com/yasha1971-coder/hw-apex-bench/tree/e8f85eb48cd704eb37cff8ffa989dd5961c5fcdd/evidence/hw-rapidgz-1). "
        "The rapidgzip experiment addresses [issue #73](https://github.com/mxmlnkn/rapidgzip/issues/73#issuecomment-7676410837).",
        "",
        f"Original size **{RAW:,} B**; BGZF archive **{ARCHIVE:,} B**; original HTSlib .gzi **{GZI:,} B**; "
        f"HTSlib archive+index **{ARCHIVE + GZI:,} B**. Reader versions: HTSlib 1.22.1 and rapidgzip 0.16.2.",
        "",
        "AMD EPYC 4344P, Linux CPU 2 (single-core affinity), BGZF archive in tmpfs/RAM; Python rapidgzip seek+read versus native HTSlib. "
        "Both explicit parallelization=1 and the omitted default have one available core in this process affinity. "
        "Read size 4 KiB, primary BGZF payload block/chunk size 16 KiB, open reader and imported index per round, "
        "250 ms warm-up, 5 ABBA cycles × 1,000 requests per round. "
        "For HTSlib its warm-up runs inside the pinned native reader. "
        "p50 is the median of per-round medians and p99 the median of per-round nearest-rank p99s, over 10 rounds per reader. "
        "A/A is the symmetric gap of the two ABBA arm medians; both readers must pass ≤3% separately per metric; both load boundaries ≤1.0.",
        "",
        "The index import measurement is outside request time and is the median of 10 imports from the same selected clean attempt "
        "(import itself has no A/A acceptance claim). Pairs have separate matched HTSlib measurements.",
        "",
        "## Primary comparison: every physical BGZF data-member start retained", "", header, separator,
    ]
    for i, row in enumerate(rows):
        pair = row["pair"]
        if i == 4:
            lines += ["", "## Native index diagnostic: different checkpoint geometry", "", header, separator]
        times = [format_us(latency(pair, metric, reader, independent, selected))
                 for metric in METRICS for reader in ("H", "R")]
        receipt = f"[raw line {row['raw_line']}](raw.jsonl#L{row['raw_line']})" if row["raw_line"] else "no clean accepted attempt"
        lines.append("| " + " | ".join([pair, "1", *times, format_us(selected_import(pair, independent, selected)),
                      f"{row['rapidgzip_index_bytes']:,}", f"{row['rapidgzip_total_bytes']:,}", row["status"], receipt]) + " |")
    lines += ["", "## Structural index checks", "",
              "There are 15,499 physical data members plus the terminal empty BGZF member. "
              "The original HTSlib GZI has 15,498 explicit entries (implicit first data member). "
              "rapidgzip 0.16.2 imports the original GZI with 15,499 points, missing the final data-member start "
              "at raw offset 253,919,232. Appending the actual terminal empty-member pair and incrementing the "
              "GZI entry count adds 16 B; the derived GZI imports 15,500 points covering all data members and EOF. "
              "The original BGZF and original GZI bytes are unchanged. "
              "The maximum raw gap is 16,384 B with the derived GZI. Native indexed_gzip/GZTOOL export after importing it "
              "failed on 0.16.2 with the window-size error recorded in [structural.json](structural.json).", "",
              "| Native index chunk | Points incl. EOF | Max raw gap (B) | indexed_gzip (B) | GZTOOL (B) | indexed_gzip total (B) | GZTOOL total (B) |",
              "|---:|---:|---:|---:|---:|---:|---:|"]
    for chunk in ("16384", "8192"):
        v = structural["native"][chunk]
        idx, gztool = v["indexed_gzip"]["bytes"], v["gztool"]["bytes"]
        lines.append(f"| {int(chunk):,} | {v['points']:,} | {v['max_raw_gap']:,} | {idx:,} | "
                     f"{gztool:,} | {ARCHIVE + idx:,} | {ARCHIVE + gztool:,} |")
    lines += ["", "Native export/import geometry is identical in each format. Native 8 KiB and GZTOOL entries above "
              "are structural checks only; the native timing pair used the 16 KiB indexed_gzip sidecar. "
              "The earlier [16 B per-point observation](https://github.com/mxmlnkn/rapidgzip/issues/73#issuecomment-7618174119) "
              "is compatible with the 16 B GZI entries; native serialized formats cover different point counts.",
              "", "Complete restoration matched the frozen source in all four primary modes and the native 16 KiB indexed_gzip mode. "
              "All completed timing rounds passed the query byte checks, including load-rejected attempts.",
              "", "## Acceptance audit", "",
              "| Pair | Clean attempts | Loaded attempts | Waits | Selected attempt | p50 A/A H / R (%) | p99 A/A H / R (%) |",
              "|---|---:|---:|---:|---:|---|---|"]
    for pair, item in independent.items():
        counts = item["counts"]
        aa = []
        for m in METRICS:
            g = item["metrics"].get(m)
            aa.append("—" if g is None else f"{g['H_gap_pct']:.6f} / {g['R_gap_pct']:.6f} "
                      + ("PASS" if g["pass"] else "withheld"))
        lines.append(f"| {pair} | {counts['CLEAN']} | {counts['LOADED']} | {counts['WAIT']} | "
                     f"{item['attempt'] or '—'} | {aa[0]} | {aa[1]} |")
    lines += ["", "Failed metrics are withheld independently without borrowing any round or metric from another attempt. "
              "The offline reducer verified every timed ABBA receipt, recomputed the admission tests and selection "
              "with exact rational arithmetic, and matched the independent selection to accepted.json.",
              "", "## Registered forecasts", "", "| Probability | Forecast | Result |", "|---|---|---|",
              *forecast_results(independent, selected, structural), "",
              "## Reproduction and receipts", "",
              "- [Calibration and acceptance protocol](CALIBRATION.md)",
              "- [Structural verification](structural.json)",
              "- [File identities](passport.json)",
              "- [Full timing receipts](raw.jsonl)",
              "- [Runner selection](accepted.json), [independently computed gates](gates.json), [admitted results CSV](results.csv)",
              "- [Preparation](prepare.py), [runner](bench.py), [offline reducer](reduce.py)",
              "", "`python reduce.py RUN_DIR OUTPUT_DIR` reproduces this report and the gate audit without a timing run.", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    passport_path = args.run / "passport.json"
    if not passport_path.exists():
        passport_path = args.output / "passport.json"
    passport = load_json(passport_path) if passport_path.exists() else None
    structural = load_json(args.run / "structural.json")
    verify_structure(structural, passport)
    gates, independent, selected = audit(args.run, passport)
    rows = result_rows(independent, selected, structural)
    report = render_report(rows, independent, selected, structural)
    args.output.mkdir(parents=True, exist_ok=True)
    with (args.output / "results.csv").open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    dump_json(args.output / "gates.json", gates)
    (args.output / "RESULTS.md").write_text(report, encoding="utf-8")
    print("Verified", ", ".join(f"{r['pair']}={r['status']}" for r in rows))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as error:
        sys.exit(f"STOP: {error}")
