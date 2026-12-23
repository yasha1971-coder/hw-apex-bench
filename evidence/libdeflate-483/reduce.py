#!/usr/bin/env python3
"""Independent exact-arithmetic reducer for HW-LIBDEFLATE-483 receipts."""

import argparse
import csv
import json
from collections import defaultdict
from fractions import Fraction
from pathlib import Path
from statistics import median


MODES = ("LD12", "ZT11", "ZT12")
ORDER_ODD = ("LD12", "ZT11", "ZT12", "ZT12", "ZT11", "LD12")
ORDER_EVEN = tuple(reversed(ORDER_ODD[:3])) + ORDER_ODD[:3]
AA_LIMIT = Fraction(3, 100)
WARM_NS = 250_000_000


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read_lines(path):
    with path.open(encoding="utf-8") as source:
        return [json.loads(line) for line in source if line.strip()]


def mode(row):
    key = {("libdeflate", 12): "LD12", ("zlib-turbo", 11): "ZT11",
           ("zlib-turbo", 12): "ZT12"}.get((row["codec"], row["level"]))
    require(key is not None, f"unknown mode {row['codec']} {row['level']}")
    return key


def hex_string(value, length):
    return isinstance(value, str) and len(value) == length and all(c in "0123456789abcdef" for c in value)


def validate_archive(row, item, historical=False):
    key = mode(row)
    require(row["input_bytes"] == item["bytes"], f"wrong input size {item['id']}/{key}")
    require(type(row["archive_bytes"]) is int and row["archive_bytes"] > 0, "bad archive size")
    require(row["archive_sha256"] is None or hex_string(row["archive_sha256"], 64), "bad archive SHA")
    require(hex_string(row["archive_crc32"], 8), "bad archive CRC32")
    require(row["cross_libdeflate_ok"] is True and row["output_guard_ok"] is True,
            f"libdeflate/canary check failed {item['id']}/{key}")
    if historical:
        require(row["kind"] == "check" and row["cross_zlib_ok"] is None, "historical decoder policy differs")
    else:
        require(row["kind"] == "timed" and row["cross_zlib_ok"] is True and row["decode_byte_equal"] is True,
                f"modern decoder check failed {item['id']}/{key}")
    return key


def archive_identity(row):
    return row["archive_bytes"], row["archive_sha256"], row["archive_crc32"]


def validate_cycle(receipt, item):
    cycle = receipt["cycle"]
    rows = receipt["rows"]
    expected_order = ORDER_ODD if cycle % 2 else ORDER_EVEN
    require(len(rows) == 6, f"not six rows in CLEAN cycle {item['id']}/{cycle}")
    for pos, (row, expected_mode) in enumerate(zip(rows, expected_order), 1):
        require(validate_archive(row, item) == expected_mode and row["cycle"] == cycle and row["position"] == pos,
                f"cycle order differs {item['id']}/{cycle}/{pos}")
        require(row["lane"] == ("A" if pos <= 3 else "B"), "wrong lane")
        require(row["warm_c_prefix_bytes"] == min(item["bytes"], 1024 * 1024), "wrong warm C prefix")
        for field in ("warm_c", "warm_d", "c", "d"):
            duration = row[f"{field}_ns"]
            iterations = row[f"{field}_iterations"]
            minimum = 1_000_000_000 if field == "d" else WARM_NS
            require(type(duration) is int and duration >= minimum and type(iterations) is int and iterations > 0,
                    f"bad {field} duration/iterations")


def mb_s(size, ns):
    return Fraction(size * 1000, 1) / ns


def relative(a, b):
    return (a - b) / b


def aa_difference(a, b):
    return 2 * abs(a - b) / (a + b)


def exact(value):
    if value is None:
        return None
    value = Fraction(value)
    return {"numerator": value.numerator, "denominator": value.denominator}


def serialize_gates(gates):
    return [{key: exact(value) if isinstance(value, Fraction) else value for key, value in gate.items()}
            for gate in gates]


def fmt(value, digits=6):
    return f"{float(value):.{digits}f}" if value is not None else ""


def write_csv(path, rows):
    require(bool(rows), f"no output rows for {path.name}")
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def historical_rows(items, receipts):
    by_id = {}
    for receipt in receipts:
        key = receipt["file_id"]
        require(key in items and "historical_expected" in items[key], f"unexpected historical input {key}")
        require(key not in by_id, f"duplicate historical receipt {key}")
        by_id[key] = receipt
    output = []
    for key, item in items.items():
        if "historical_expected" not in item:
            continue
        expected = item["historical_expected"]
        require(set(expected) == set(MODES), f"historical expected mode set differs: {key}")
        receipt = by_id.get(key)
        measured = {}
        if receipt and receipt["status"] == "PASS":
            require(len(receipt["rows"]) == len(MODES), f"partial historical PASS: {key}")
            for row in receipt["rows"]:
                label = validate_archive(row, item, historical=True)
                require(label not in measured, f"duplicate historical codec {key}/{label}")
                measured[label] = row
        for label in MODES:
            actual = measured[label]["archive_bytes"] if label in measured else None
            output.append({"file_id": key, "codec": label, "expected_bytes": expected[label],
                           "actual_bytes": actual, "delta_bytes": actual - expected[label] if actual is not None else None,
                           "exact": actual == expected[label] if actual is not None else None,
                           "archive_sha256": measured[label]["archive_sha256"] if label in measured else None,
                           "wrapped_payload_equal": measured[label]["wrapped_payload_equal"] if label in measured else None,
                           "receipt_status": receipt["status"] if receipt else "MISSING"})
    return output


def modern_rows(items, receipts):
    clean = defaultdict(dict)
    attempts = defaultdict(set)
    loaded_attempts = defaultdict(int)
    counts = defaultdict(lambda: defaultdict(int))
    identities = set()
    for receipt in receipts:
        key, cycle, attempt = receipt["file_id"], receipt["cycle"], receipt["attempt"]
        require(key in items, f"unknown input {key}")
        require(type(cycle) is int and 1 <= cycle <= 5 and type(attempt) is int and attempt >= 1,
                "bad cycle or attempt identifier")
        require(attempt not in attempts[(key, cycle)], f"duplicate attempt {key}/{cycle}/{attempt}")
        attempts[(key, cycle)].add(attempt)
        status = receipt["status"]
        require(status in ("CLEAN", "LOADED", "WAIT", "ERROR"), "unknown attempt status")
        counts[key][status] += 1
        require(cycle not in clean[key], f"attempt after admitted CLEAN {key}/{cycle}")
        if status in ("CLEAN", "LOADED"):
            start, end = receipt["start"], receipt["end"]
            require(start["affinity"] == end["affinity"] == [2] and start["nproc"] == end["nproc"] == 1, "wrong timed affinity")
            require(receipt["long"] == (receipt["elapsed_s"] > 300), "incorrect duration class")
            if receipt["long"]:
                admitted = start["load1"] < 0.3 and start["foreign_max_pct"] <= 10 and end["foreign_max_pct"] <= 10
            else:
                admitted = start["load1"] <= 1 and end["load1"] <= 1
            require(admitted == (status == "CLEAN"), "incorrect load admission")
            identities.add((receipt["inputs_sha256"], receipt["binary_sha256"]))
            require(all(hex_string(x, 64) for x in next(iter(identities))), "invalid run identity")
            require(len(identities) == 1, "mixed input/binary identities")
            validate_cycle(receipt, items[key])
            if status == "LOADED":
                loaded_attempts[(key, cycle)] += 1
                require(loaded_attempts[(key, cycle)] <= 3, "loaded retry budget exceeded")
        if status != "CLEAN":
            continue
        require(loaded_attempts[(key, cycle)] < 3, "timed attempt after exhausted budget")
        clean[key][cycle] = receipt["rows"]

    gates, by_file, out = [], {}, []
    for key, item in items.items():
        by_mode = defaultdict(list)
        for cycle in sorted(clean[key]):
            for row in clean[key][cycle]:
                by_mode[mode(row)].append(row)
        complete = set(clean[key]) == set(range(1, 6))
        by_file[key] = {}
        for label in MODES:
            samples = by_mode[label]
            identity = archive_identity(samples[0]) if samples else None
            require(all(archive_identity(row) == identity for row in samples), f"archive differs between CLEAN samples {key}/{label}")
            size = identity[0] if identity else None
            result = {"size": size, "c": None, "d": None}
            row_out = {"file_id": key, "group": item["group"], "codec": label, "input_bytes": item["bytes"],
                       "archive_bytes": size, "archive_sha256": identity[1] if identity else None,
                       "clean_cycles": len(clean[key]), "loaded_attempts": counts[key]["LOADED"],
                       "waits": counts[key]["WAIT"], "error_attempts": counts[key]["ERROR"]}
            for metric in ("c", "d"):
                a = b = gap = None
                accepted = False
                if complete:
                    lanes = {lane: [Fraction(row[f"{metric}_ns"], row[f"{metric}_iterations"])
                                    for row in samples if row["lane"] == lane] for lane in ("A", "B")}
                    require(len(lanes["A"]) == len(lanes["B"]) == 5, "not five samples per lane")
                    a, b = median(lanes["A"]), median(lanes["B"])
                    gap = aa_difference(a, b)
                    accepted = gap <= AA_LIMIT
                if accepted:
                    result[metric] = a
                gates.append({"file_id": key, "codec": label, "metric": metric.upper(),
                              "a_ns_per_call": a, "b_ns_per_call": b, "gap": gap, "passed": accepted,
                              "status": "PASS" if accepted else "AA_FAIL" if complete else "INCOMPLETE"})
                row_out[f"{metric}_mb_s"] = fmt(mb_s(item["bytes"], a) if accepted else None)
                row_out[f"{metric}_aa_pct"] = fmt(gap * 100 if gap is not None else None)
                row_out[f"{metric}_status"] = "PASS" if accepted else "AA_FAIL" if complete else "INCOMPLETE"
            by_file[key][label] = result
            out.append(row_out)
    return out, by_file, gates


def combine_groups(items, by_file):
    groups = defaultdict(list)
    for key, item in items.items():
        groups[item["group"]].append(key)
    output = []
    for group, keys in groups.items():
        input_bytes = sum(items[key]["bytes"] for key in keys)
        aggregate = {}
        for label in MODES:
            modes = [by_file[key][label] for key in keys]
            result = {field: sum(m[field] for m in modes) if all(m[field] is not None for m in modes) else None
                      for field in ("size", "c", "d")}
            aggregate[label] = result
        baseline = aggregate["LD12"]
        for label, result in aggregate.items():
            delta = relative(result["size"], baseline["size"]) * 100 if result["size"] is not None and baseline["size"] is not None else None
            c_factor = result["c"] / baseline["c"] if result["c"] is not None and baseline["c"] is not None else None
            d_factor = baseline["d"] / result["d"] if result["d"] is not None and baseline["d"] is not None else None
            paired_sizes = [(by_file[key][label]["size"], by_file[key]["LD12"]["size"]) for key in keys]
            comparable = all(a is not None and b is not None for a, b in paired_sizes)
            output.append({"group": group, "codec": label, "input_files": len(keys), "input_bytes": input_bytes,
                           "archive_bytes": result["size"], "size_delta_pct_vs_ld12": fmt(delta),
                           "smaller_files": sum(a < b for a, b in paired_sizes) if comparable else None,
                           "equal_files": sum(a == b for a, b in paired_sizes) if comparable else None,
                           "larger_files": sum(a > b for a, b in paired_sizes) if comparable else None,
                           "c_mb_s": fmt(mb_s(input_bytes, result["c"]) if result["c"] is not None else None),
                           "c_time_factor_vs_ld12": fmt(c_factor),
                           "d_mb_s": fmt(mb_s(input_bytes, result["d"]) if result["d"] is not None else None),
                           "d_speed_factor_vs_ld12": fmt(d_factor)})
    return output


def markdown(out, groups, files, historical, gates):
    valid_anchors = [row for row in historical if row["actual_bytes"] is not None]
    exact_anchors = sum(row["exact"] is True for row in historical)
    expected = {(r["file_id"], r["codec"]): r["expected_bytes"] for r in historical}
    current_sizes = {(r["file_id"], r["codec"]): r["archive_bytes"] for r in files}
    current_exact = sum(current_sizes.get(k) == v for k, v in expected.items())
    times = {(g["file_id"], g["codec"], g["metric"]): g["a_ns_per_call"] for g in gates if g["passed"]}
    new_ids = [r["file_id"] for r in files if r["group"] in ("genome", "fastq", "source") and r["codec"] == "LD12"]
    genome_ids = [r["file_id"] for r in files if r["group"] in ("genome", "fastq") and r["codec"] == "LD12"]

    def speed_ratio(file_id, metric):
        left, right = times.get((file_id, "LD12", metric)), times.get((file_id, "ZT12", metric))
        return left / right if left is not None and right is not None else None

    def verdict(value, predicate):
        return "WITHHELD" if value is None else "HIT" if predicate(value) else "MISS"

    def median_ratio(metric):
        ratios = [speed_ratio(k, metric) for k in new_ids]
        return median(ratios) if all(v is not None for v in ratios) else None

    genome_pairs = [(current_sizes.get((k, "LD12")), current_sizes.get((k, "ZT12"))) for k in genome_ids]
    gain = None
    if genome_pairs and all(a is not None and b is not None for a, b in genome_pairs):
        ld = sum(a for a, _ in genome_pairs)
        gain = Fraction(ld - sum(b for _, b in genome_pairs), ld)
    all_ids = [r["file_id"] for r in files if r["codec"] == "LD12"]
    d_ratios = [speed_ratio(k, "D") for k in all_ids]
    d_inside = sum(Fraction(95, 100) <= v <= Fraction(105, 100) for v in d_ratios if v is not None)
    d_count = sum(v is not None for v in d_ratios)
    c_median, d_median = median_ratio("C"), median_ratio("D")
    size_pairs = [(current_sizes.get((k, "LD12")), current_sizes.get((k, "ZT12"))) for k in new_ids]
    nsmaller = sum(b < a for a, b in size_pairs) if all(a is not None and b is not None for a, b in size_pairs) else None
    forecast_rows = [
        "| Forecast | Probability | Measured | Verdict |", "|---|---:|---|---|",
        f"| Historical 39/39 raw sizes | Coordinator 70%, HW 80% | {exact_anchors}/{len(historical)} | {verdict(exact_anchors if len(valid_anchors) == len(historical) else None, lambda n: n == len(historical))} |",
        f"| Combined chr1 + FASTQ Z12 byte gain <0.3% | Coordinator 60%, HW 55% | {fmt(gain*100) if gain is not None else 'WITHHELD'}% | {verdict(gain, lambda g: g < Fraction(3,1000))} |",
        f"| Z12 per-file D speed within 0.95–1.05× L12 | Coordinator 80% | {d_inside}/{d_count} admitted pairs | {verdict(d_inside if d_count == len(all_ids) else None, lambda n: n == len(all_ids))} |",
        f"| Novel-input median Z12 C speed 0.40–0.65× L12 | HW 70% | {fmt(c_median) if c_median is not None else 'WITHHELD'}× | {verdict(c_median, lambda r: Fraction(40,100) <= r <= Fraction(65,100))} |",
        f"| Novel-input median Z12 D speed 0.55–0.85× L12 | HW 65% | {fmt(d_median) if d_median is not None else 'WITHHELD'}× | {verdict(d_median, lambda r: Fraction(55,100) <= r <= Fraction(85,100))} |",
        f"| Z12 smaller on at least 2 of 3 novel inputs | HW 60% | {nsmaller if nsmaller is not None else 'WITHHELD'}/{len(new_ids)} | {verdict(nsmaller, lambda n: n >= 2)} |",
    ]
    group_rows = ["| Group | Codec | Files | Raw B | DEFLATE B | Delta vs LD12 (%) | Smaller/equal/larger | C MB/s | C time / LD12 | D MB/s | D speed / LD12 |",
                  "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for row in groups:
        values = [row[key] for key in ("group", "codec", "input_files", "input_bytes", "archive_bytes", "size_delta_pct_vs_ld12")]
        values.append("/".join(str(row[key]) for key in ("smaller_files", "equal_files", "larger_files")) if row["smaller_files"] is not None else None)
        values.extend(row[key] for key in ("c_mb_s", "c_time_factor_vs_ld12", "d_mb_s", "d_speed_factor_vs_ld12"))
        group_rows.append("| " + " | ".join(str(v) if v is not None and v != "" else "WITHHELD" for v in values) + " |")
    file_rows = ["| File | Codec | DEFLATE B | C MB/s | C A/A (%) | D MB/s | D A/A (%) | CLEAN cycles |",
                 "|---|---|---:|---:|---:|---:|---:|---:|"]
    for row in files:
        values = [row[key] for key in ("file_id", "codec", "archive_bytes", "c_mb_s", "c_aa_pct", "d_mb_s", "d_aa_pct", "clean_cycles")]
        file_rows.append("| " + " | ".join(str(v) if v is not None and v != "" else "WITHHELD" for v in values) + " |")
    text = ["# HW-LIBDEFLATE-483 measured results", "",
            "Historical libdeflate v1.26 and zlib-turbo `6c2af987` are used solely for raw-byte reproduction. Modern libdeflate v1.27 and zlib-turbo v1.2.3 are the timed pair. AMD EPYC 4344P, CPU2 pinned, GCC 11.4 -O2, one worker, resident RAM, whole-file raw DEFLATE, median five per lane. Exact [source pins](sources.json), [binary and execution passport](passport.json), [inputs and SHA-256](inputs.json) and [preregistration](CALIBRATION.md). All speeds refer to these measured versions and this host.", "",
            "[Upstream published raw counts](https://github.com/icodywu/zlib-turbo/blob/6c2af987ca5da66ee220146e97f12e9b03becfba/turbo/results/levels10-12_epyc9334.txt), [historical reproduction CSV](historical.csv), [modern full CSV](per-file.csv), [group CSV](groups.csv), [gates](gates.json) and [raw timing receipts](raw.jsonl).", "", "## Historical size reproduction", "",
            f"{exact_anchors}/{len(valid_anchors)} measured historical codec/file sizes match their published raw-byte anchors exactly ({len(historical)} expected anchors in the manifest).",
            "Historical outputs were verified using the libdeflate decoder only. See `historical.csv` for every expected and actual size and any wrapped-payload control.", "",
            f"{current_exact}/{len(historical)} modern reference codec/file sizes match the same historical anchors. The speed comparison uses the current released binaries.", "",
            "## Modern group totals", "", "Negative size delta is smaller. C time factor >1 is slower compression; D speed factor >1 is faster decompression. MB/s uses decimal bytes.", "",
            *group_rows, "", "Group throughput = total input bytes / sum of lane A per-file median seconds. A group metric is withheld if any constituent file/codec metric is withheld. Size totals are summed only with every constituent size available.", "",
            "## Registered forecasts", "", "Decisions use exact integer bytes or rational lane timing fractions, before display rounding.", "", *forecast_rows, "",
            "## Modern per-file observations", "", *file_rows, "",
            f"A/A accepted {sum(g['passed'] for g in gates)}/{len(gates)} codec/file/metric comparisons. Five lane A and five lane B observations are required; median lane A is reported only when the symmetric relative difference between lane medians is no more than 3%. Incomplete files and rejected metrics are explicitly withheld. All selected rows were verified for stable archive identity, round trip through both decoder implementations, and output guard integrity.", "",
            "The exact pre-rounding A/A fractions and lane median times are retained in `gates.json`. All receipt rows are retained separately in `raw.jsonl`.", ""]
    (out / "RESULTS.md").write_text("\n".join(text), encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("historical", type=Path)
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    raw_inputs = json.loads(args.inputs.read_text(encoding="utf-8"))["inputs"]
    items = {item["id"]: item for item in raw_inputs}
    require(len(items) == len(raw_inputs) and bool(items), "duplicate or absent manifest inputs")
    for item in items.values():
        require(item["id"] and item["group"] and type(item["bytes"]) is int and item["bytes"] > 0 and hex_string(item["sha256"], 64), "bad manifest input")
    historical = historical_rows(items, read_lines(args.historical))
    per_file, by_file, gates = modern_rows(items, read_lines(args.raw))
    groups = combine_groups(items, by_file)
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output / "historical.csv", historical)
    write_csv(args.output / "per-file.csv", per_file)
    write_csv(args.output / "groups.csv", groups)
    (args.output / "gates.json").write_text(json.dumps(serialize_gates(gates), indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    markdown(args.output, groups, per_file, historical, gates)


if __name__ == "__main__":
    main()
