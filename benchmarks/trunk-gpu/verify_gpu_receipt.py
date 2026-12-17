#!/usr/bin/env python3
"""Validate the H100 receipt before accepting any TRUNK timing cells."""

import argparse
import hashlib
import json
import math
import statistics
import tarfile
from pathlib import Path


CODEC_SHA = "e2cb0463c30d6d3dcce7321cc0ac80f779a09b30"
INPUTS = {
    "chr1.fa": "04ee6db2e94ccc4daddc168453189d8c17a01454ba67ac0443a73a0401408ee0",
    "clean.fastq": "4904f5398e602a1e7fb0f9490897f7dc2bbf36d4faf045e33dd8d0770284cf60",
}
CPU_ARCHIVES = {
    "chr1.fa": "857c0a122392563294881aed06a497bcec46970fe1dfaf141a8f8252743e6406",
    "clean.fastq": "7f2016639479fef9d7d831dc600de49f70d6af920a1a3f4736cd0cae4a8d9d85",
}
CPU_RANGES = {
    ("chr1.fa", 4096): "37679c00aa1b41cb2d6dd9584dc0e6981878db0db25d2f7416cff25c4864e9d1",
    ("chr1.fa", 65536): "eb5b65d4d3811646174b4c8a5f2cc472c3933808d9081fc2d6737cb18360d550",
    ("clean.fastq", 4096): "350956bbe9da3f07cfbf628142d1f7ee0f1a6793bfda150d82ec349e2bf2451f",
    ("clean.fastq", 65536): "5ae87721d1b21b892407819b68b9e706c4b999f5188d0f67a8ff6c86656bebea",
}
FULL_PATHS = ("aceapex", "nvcomp-zstd", "nvcomp-lz4", "nvcomp-ans")
FULL_MODES = ("vram", "pinned-h2d-decode")
READ_SIZES = (4096, 65536)
AA_LIMIT = 5.0
MAX_UNPACKED = 64 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def is_digest(value):
    return isinstance(value, str) and len(value) == 64 and all(char in "0123456789abcdef" for char in value)


def unpack(receipt):
    members = {}
    total = 0
    with tarfile.open(receipt, mode="r:gz") as archive:
        for member in archive:
            if member.isdir():
                require(member.name.rstrip("/") == "results", "unexpected receipt directory")
                continue
            require(member.isfile() and member.name.count("/") == 1 and member.name.startswith("results/"),
                    "unexpected receipt entry")
            require(member.name not in members and all(part not in {"", ".", ".."} for part in member.name.split("/")),
                    "invalid or duplicate receipt entry")
            total += member.size
            require(total <= MAX_UNPACKED, "oversize receipt")
            file = archive.extractfile(member)
            require(file is not None, "unreadable receipt entry")
            members[member.name] = file.read().decode("utf-8", errors="strict")
    return members


def read_sums(text, names):
    lines = text.splitlines()
    require(len(lines) == 2 * len(names), "incomplete SHA/size record")
    records = {}
    for name, line in zip(names, lines[:len(names)]):
        sha, found = line.split()
        require(found == name and is_digest(sha), f"invalid SHA record for {name}")
        records[name] = {"sha256": sha}
    for name, line in zip(names, lines[len(names):]):
        size, found = line.split()
        require(found == name and size.isdecimal() and int(size) > 0, f"invalid size record for {name}")
        records[name]["bytes"] = int(size)
    return records


def percentile99(samples):
    return sorted(samples)[math.ceil(len(samples) * 0.99) - 1]


def aa_percent(a, b):
    return 100 * abs(a - b) / ((a + b) / 2)


def check_row(row, raw, ace, path, read_bytes):
    require(row["path"] == path and row["byte_equal"] is True and row["raw_bytes"] == raw["bytes"],
            f"{path}: wrong corpus or failed byte verification")
    require(type(row["stored_bytes"]) is int and row["stored_bytes"] > 0 and
            type(row["temp_bytes"]) is int and row["temp_bytes"] >= 0 and
            is_digest(row["archive_sha256"]) and is_digest(row["output_sha256"]), f"{path}: missing sizes or SHA")
    if path.startswith("aceapex-"):
        require(row["stored_bytes"] == ace["bytes"] and row["archive_sha256"] == ace["sha256"],
                f"{path}: ACEAPEX archive identity differs")
    require(row["read_bytes"] == read_bytes and row["windows"] == (1000 if read_bytes else 0),
            f"{path}: wrong request geometry")
    if not read_bytes:
        require(row["output_sha256"] == raw["sha256"], f"{path}: complete output SHA differs")
    samples = row["samples_ms"]
    require(isinstance(samples, list) and len(samples) == (2000 if read_bytes else 10) and
            all(type(value) in (float, int) and math.isfinite(value) and value > 0 for value in samples),
            f"{path}: missing or invalid timing samples")
    midpoint = len(samples) // 2
    halves = samples[:midpoint], samples[midpoint:]
    median = statistics.median(samples)
    aa_median = aa_percent(*map(statistics.median, halves))
    result = {key: value for key, value in row.items() if key != "samples_ms"}
    result.update(p50_ms=median, aa_p50_pct=aa_median, p50_accepted=aa_median <= AA_LIMIT)
    if read_bytes:
        aa_p99 = aa_percent(*map(percentile99, halves))
        result.update(p99_ms=percentile99(samples), aa_p99_pct=aa_p99, p99_accepted=aa_p99 <= AA_LIMIT)
    return result


def verify(receipt, lifecycle, bench_sha=None):
    life = json.loads(lifecycle.read_text(encoding="utf-8"))
    digest = hashlib.sha256(receipt.read_bytes()).hexdigest()
    require(life.get("receipt_sha256") == digest and life.get("confirmed_deleted") is True and
            life.get("last_stage") == "complete", "receipt or provider deletion unconfirmed")
    rate = life.get("compute_rate_usd_h")
    elapsed = life.get("controller_elapsed_s")
    require(type(rate) in (int, float) and 0 < rate <= 4.39 and type(elapsed) in (int, float) and elapsed > 0
            and rate * elapsed / 3600 <= 15, "missing or exceeded compute cost limit")
    contents = unpack(receipt)
    get = lambda name: contents["results/" + name]
    state = json.loads(get("state.json"))
    require(state.get("status") == 0 and state.get("codec_sha") == CODEC_SHA and
            isinstance(state.get("benchmark_sha"), str) and len(state["benchmark_sha"]) == 40 and
            (bench_sha is None or state["benchmark_sha"] == bench_sha), "incomplete run or wrong source commit")
    require(get("gpu.csv").splitlines()[1].startswith("NVIDIA H100 "), "unexpected GPU")
    require("Negative corrupt header PASS" in get("worker.log"), "missing ACEAPEX negative control")
    results = []
    for corpus, expected_sha in INPUTS.items():
        raw = read_sums(get(corpus + "-input.txt"), [corpus])[corpus]
        require(raw["sha256"] == expected_sha, f"unexpected {corpus} input SHA")
        input_archive = read_sums(get(corpus + "-archive.txt"), [corpus + ".aet", corpus + ".restored"])
        ace = input_archive[corpus + ".aet"]
        require(ace["sha256"] == CPU_ARCHIVES[corpus],
                f"GPU archive differs from the measured CPU archive: {corpus}")
        require(input_archive[corpus + ".restored"] == raw, f"CPU archive restore differs: {corpus}")
        rows = [json.loads(line) for suffix in ("-ace.jsonl", "-nvcomp.jsonl")
                for line in get(corpus + suffix).splitlines()]
        by_path = {row["path"]: row for row in rows}
        expected_paths = {f"{name}-{mode}" for name in FULL_PATHS for mode in FULL_MODES}
        expected_paths.update(f"aceapex-range-{size}" for size in READ_SIZES)
        require(len(rows) == len(by_path) and set(by_path) == expected_paths, f"{corpus}: wrong row set")
        for codec in FULL_PATHS:
            a, b = [by_path[f"{codec}-{mode}"] for mode in FULL_MODES]
            require((a["archive_sha256"], a["stored_bytes"]) == (b["archive_sha256"], b["stored_bytes"]),
                    f"{codec}: H2D and resident archive differ")
        for path, row in by_path.items():
            width = int(path.rsplit("-", 1)[1]) if path.startswith("aceapex-range-") else 0
            if width:
                require(row["output_sha256"] == CPU_RANGES[(corpus, width)],
                        f"{corpus}/{width}: CPU and GPU range aggregate SHA differs")
            accepted = check_row(row, raw, ace, path, width)
            accepted.update(corpus=corpus, input_sha256=raw["sha256"])
            results.append(accepted)
    return {"codec_sha": CODEC_SHA, "benchmark_sha": state["benchmark_sha"], "receipt_sha256": digest,
            "compute_cost_upper_estimate_usd": rate * elapsed / 3600, "rows": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("lifecycle", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--benchmark-sha")
    args = parser.parse_args()
    report = verify(args.receipt, args.lifecycle, args.benchmark_sha)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Verified {len(report['rows'])} GPU rows; withheld metrics are marked by their A/A flags.")


if __name__ == "__main__":
    main()
