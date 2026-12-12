#!/usr/bin/env python3
"""Render the two chr1 Pareto fronts from a checked HW-ADAPT-MEAS-1 run."""
import argparse
import collections
import json
from math import ceil
from pathlib import Path
from statistics import median

LABELS = {
    "aceapex": "ACEAPEX fast 3", "aceapex-interactive": "ACEAPEX interactive 2",
    "bgzf": "BGZF (htslib)", "zstd": "zstd-seekable 3",
    "indexed-gzip-262144": "indexed_gzip 256 KiB",
    "indexed-gzip-4194304": "indexed_gzip 4 MiB", "rapidgzip-4194304": "rapidgzip 4 MiB",
    "blosc2-lz4-16384": "Blosc2 LZ4, 16 KiB", "blosc2-lz4-65536": "Blosc2 LZ4, 64 KiB",
    "blosc2-zstd-16384": "Blosc2 Zstd, 16 KiB", "blosc2-zstd-65536": "Blosc2 Zstd, 64 KiB",
}
AA = {"indexed-gzip-262144-AA": "indexed-gzip-262144",
      "blosc2-zstd-65536-AA": "blosc2-zstd-65536"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def need(ok, message):
    if not ok:
        raise RuntimeError(message)


def calculate(raw):
    manifest = read(raw / "manifest.json")
    summary = read(raw / "timings.summary.json")
    rows = collections.defaultdict(dict)
    for line in (raw / "timings.jsonl").read_text(encoding="utf-8").splitlines():
        entry = json.loads(line)
        name = entry["reader"]
        number = entry["round"]
        samples = sorted(entry["request_ns"])
        need(number not in rows[name] and len(samples) == 1000 and min(samples) > 0,
             f"invalid round for {name}")
        rows[name][number] = (median(samples), samples[ceil(len(samples) * .99) - 1], entry["setup_ns"])
    need(set(rows) == set(LABELS) | set(AA), "reader grid differs")
    need(all(set(rounds) == set(range(1, 6)) for rounds in rows.values()), "round grid differs")
    metrics = {}
    for name, rounds in rows.items():
        p50, p99, setup = zip(*rounds.values())
        metrics[name] = {"p50_ns": median(p50), "p99_ns": median(p99),
                         "setup_ns": None if setup[0] is None else median(setup)}
    need(metrics == summary["readers"], "timings summary disagrees with raw observations")
    for alias, name in AA.items():
        a, b = (metrics[key]["p50_ns"] for key in (alias, name))
        gap = abs(a - b) / ((a + b) / 2)
        need(gap <= .05 and summary["aa"][name] == gap, f"A/A failed for {name}")
    points = []
    for name, record in manifest["readers"].items():
        points.append({"name": name, "archive": record["archive"]["bytes"],
                       "index": (record.get("index") or {}).get("bytes", 0), **metrics[name]})
    for point in points:
        point["stored"] = point["archive"] + point["index"]
    for axis in ("p50_ns", "p99_ns"):
        for a in points:
            a[axis + "_pareto"] = not any(
                (b["stored"] <= a["stored"] and b[axis] <= a[axis])
                and (b["stored"] < a["stored"] or b[axis] < a[axis])
                for b in points)
    return manifest, summary, sorted(points, key=lambda point: point["stored"])


def table(manifest, points):
    output = [
        "| Reader | Block / spacing | Archive B | Sidecar B | Total B | Stored % | p50 µs | p99 µs | Open/import µs | Size/p50 Pareto | Size/p99 Pareto |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|",
    ]
    for point in points:
        name = point["name"]
        profile = manifest["readers"][name]
        if "spacing_bytes" in profile:
            spacing = profile["spacing_bytes"]
            block = "256 KiB target" if spacing == 262144 else "4 MiB target"
        elif "chunk_bytes" in profile:
            block = f"{profile['block_bytes'] // 1024} KiB in 64 KiB chunks"
        else:
            block = "16 KiB"
        setup = point["setup_ns"]
        output.append("| " + " | ".join([
            LABELS[name], block, f"{point['archive']:,}", f"{point['index']:,}",
            f"{point['stored']:,}", f"{100 * point['stored'] / manifest['raw']['bytes']:.3f}",
            f"{point['p50_ns'] / 1000:.3f}", f"{point['p99_ns'] / 1000:.3f}",
            f"{setup / 1000:.3f}" if setup is not None else "—",
            "Yes" if point["p50_ns_pareto"] else "", "Yes" if point["p99_ns_pareto"] else "",
        ]) + " |")
    return "\n".join(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    args = parser.parse_args()
    manifest, _, points = calculate(args.raw)
    print(table(manifest, points))
