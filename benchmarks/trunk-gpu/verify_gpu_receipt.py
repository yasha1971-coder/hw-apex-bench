#!/usr/bin/env python3
"""Validate the H100 receipt before accepting any TRUNK timing cells."""

import argparse
import csv
import hashlib
import io
import json
import math
import re
import statistics
import sys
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
QUALIFIED_RECEIPT = "bbaca79ac1b65e3b4245f26ebd2958f113ddfccb24bc97576140dc538ffc3c29"
QUALIFIED_BENCH = "3dec241b94b2671bb29e4b5b6dd76655301e65e8"
END_TELEMETRY_ERROR = 'Field "clocks.current.mem" is not a valid field to query.'
PUBLIC_SCHEMA = "hw-trunk-gpu-public-v1"
PUBLIC_PROJECTION_SHA256 = "5d0ce83e4c30afe57f471ad361bdaa211bc98f8d9e3621ff3c19299d735ad084"
ROW_KEYS = {"path", "raw_bytes", "stored_bytes", "temp_bytes", "windows", "read_bytes", "byte_equal",
            "archive_sha256", "output_sha256", "samples_ms"}
PUBLIC_BINARIES = {"aceapex", "trunk_ace_gpu", "trunk_nv_gpu", "libaceapex_gpu.so.1", "libnvcomp.so.5"}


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


def summarize_rows(corpus, raw, ace, restored, rows):
    require(raw["sha256"] == INPUTS[corpus] and type(raw["bytes"]) is int and raw["bytes"] > 0,
            f"unexpected {corpus} input SHA or size")
    require(ace["sha256"] == CPU_ARCHIVES[corpus] and type(ace["bytes"]) is int and ace["bytes"] > 0,
            f"GPU archive differs from the measured CPU archive: {corpus}")
    require(restored == raw, f"CPU archive restore differs: {corpus}")
    require(all(set(row) == ROW_KEYS for row in rows), f"{corpus}: row fields differ")
    by_path = {row["path"]: row for row in rows}
    expected_paths = {f"{name}-{mode}" for name in FULL_PATHS for mode in FULL_MODES}
    expected_paths.update(f"aceapex-range-{size}" for size in READ_SIZES)
    require(len(rows) == len(by_path) and set(by_path) == expected_paths, f"{corpus}: wrong row set")
    for codec in FULL_PATHS:
        a, b = [by_path[f"{codec}-{mode}"] for mode in FULL_MODES]
        require((a["archive_sha256"], a["stored_bytes"]) == (b["archive_sha256"], b["stored_bytes"]),
                f"{codec}: H2D and resident archive differ")
    results = []
    for path, row in by_path.items():
        width = int(path.rsplit("-", 1)[1]) if path.startswith("aceapex-range-") else 0
        if width:
            require(row["output_sha256"] == CPU_RANGES[(corpus, width)],
                    f"{corpus}/{width}: CPU and GPU range aggregate SHA differs")
        accepted = check_row(row, raw, ace, path, width)
        accepted.update(corpus=corpus, input_sha256=raw["sha256"])
        results.append(accepted)
    return results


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
    # The first qualified H100 run finished all decode cells, but its final,
    # optional clock telemetry query used an unsupported alias. It exited 2
    # after writing GPU output, all SHA receipts, and timings. Retain the
    # original worker status and require the exact telemetry error; all
    # measurement and lifecycle checks below still apply without exception.
    end_telemetry = contents.get("results/gpu-end.csv", "").strip()
    telemetry_failed = (digest == QUALIFIED_RECEIPT and
                        state.get("status") == 2 and
                        end_telemetry == END_TELEMETRY_ERROR and
                        "results/end-utc.txt" not in contents)
    require((state.get("status") == 0 or telemetry_failed) and state.get("codec_sha") == CODEC_SHA and
            isinstance(state.get("benchmark_sha"), str) and len(state["benchmark_sha"]) == 40 and
            (bench_sha is None or state["benchmark_sha"] == bench_sha), "incomplete run or wrong source commit")
    require(get("gpu.csv").splitlines()[1].startswith("NVIDIA H100 "), "unexpected GPU")
    require("Negative corrupt header PASS" in get("worker.log"), "missing ACEAPEX negative control")
    results = []
    for corpus in INPUTS:
        raw = read_sums(get(corpus + "-input.txt"), [corpus])[corpus]
        input_archive = read_sums(get(corpus + "-archive.txt"), [corpus + ".aet", corpus + ".restored"])
        ace = input_archive[corpus + ".aet"]
        rows = [json.loads(line) for suffix in ("-ace.jsonl", "-nvcomp.jsonl")
                for line in get(corpus + suffix).splitlines()]
        results.extend(summarize_rows(corpus, raw, ace, input_archive[corpus + ".restored"], rows))
    return {"codec_sha": CODEC_SHA, "benchmark_sha": state["benchmark_sha"], "receipt_sha256": digest,
            "worker_status": state["status"],
            "post_measurement_telemetry_warning": end_telemetry if telemetry_failed or end_telemetry.startswith("Field ") else None,
            "compute_cost_upper_estimate_usd": rate * elapsed / 3600, "rows": results}


def canonical_sha256(record):
    encoded = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                         allow_nan=False).encode("ascii")
    return hashlib.sha256(encoded).hexdigest()


def unique_json_fields(pairs):
    record = {}
    for key, value in pairs:
        require(key not in record, "duplicate JSON key")
        record[key] = value
    return record


def public_passport(get):
    gpu = list(csv.reader(io.StringIO(get("gpu.csv")), skipinitialspace=True))
    require(len(gpu) == 2 and len(gpu[1]) == 6 and gpu[1][0] == "NVIDIA H100 80GB HBM3" and
            re.fullmatch(r"\d+\.\d+\.\d+", gpu[1][1]) is not None, "unexpected GPU passport")
    model, driver, sm, mem, capacity, power = gpu[1]
    cpu = dict(line.split(":", 1) for line in get("cpu.txt").splitlines() if ":" in line)
    cpu_model = cpu["Model name"].strip()
    require(cpu_model == "Intel(R) Xeon(R) Platinum 8468", "unexpected CPU model")
    build = get("build-versions.txt")
    binaries = {}
    for line in build.splitlines():
        parts = line.split()
        if len(parts) == 2 and is_digest(parts[0]):
            basename = parts[1].rsplit("/", 1)[-1]
            require(basename in PUBLIC_BINARIES and basename not in binaries, "unexpected binary digest")
            binaries[basename] = parts[0]
    require(set(binaries) == PUBLIC_BINARIES, "missing binary digest")
    compiler = re.search(r"^g\+\+ \(Ubuntu [0-9.\-a-zA-Z]+\) ([0-9.]+)$", build, re.MULTILINE)
    cuda = re.search(r"^Cuda compilation tools, release [\d.]+, V([\d.]+)$", build, re.MULTILINE)
    zstd = re.search(r"^libzstd-dev:amd64\s+([0-9a-zA-Z.+:\-]+)$", build, re.MULTILINE)
    ssl = re.search(r"^libssl-dev:amd64\s+([0-9a-zA-Z.+:\-]+)$", build, re.MULTILINE)
    require(all(match is not None for match in (compiler, cuda, zstd, ssl)), "missing compiler passport")
    require("zstd_commit=916e8e70b33317d469a41ee837e47317807815c8" in build and
            "nvcomp_version=5.3.0.16" in build, "dependency pin differs")
    return {
        "gpu_model": model, "driver_version": driver,
        "max_sm_mhz": int(sm.removesuffix(" MHz")), "max_memory_mhz": int(mem.removesuffix(" MHz")),
        "memory_mib": int(capacity.removesuffix(" MiB")), "power_limit_w": float(power.removesuffix(" W")),
        "cpu_model": cpu_model, "cpu_architecture": cpu["Architecture"].strip(),
        "compiler_version": compiler.group(1), "cuda_compiler_version": cuda.group(1),
        "system_zstd_version": zstd.group(1), "system_openssl_version": ssl.group(1),
        "encoder_zstd_commit": "916e8e70b33317d469a41ee837e47317807815c8", "nvcomp_version": "5.3.0.16",
        "binary_sha256": binaries,
        "encoder_level": 12, "encoder_threads": 1, "encoder_profile": "default",
        "gpu_architecture": "sm_90", "nvcomp_chunk_bytes": 65536,
        "plan_flag": "ACEAPEX_GPU_VALIDATE_ZSTD", "timed_decode_flags": 0,
    }


def project_public(receipt, lifecycle, output):
    """Export only the qualified observations; the private receipt is never copied."""
    qualified = verify(receipt, lifecycle, QUALIFIED_BENCH)
    require(qualified["receipt_sha256"] == QUALIFIED_RECEIPT, "public projection source differs")
    contents = unpack(receipt)
    get = lambda name: contents["results/" + name]
    life = json.loads(lifecycle.read_text(encoding="utf-8"))
    record = {key: qualified[key] for key in ("codec_sha", "benchmark_sha", "receipt_sha256", "worker_status",
                                               "post_measurement_telemetry_warning")}
    record.update(schema=PUBLIC_SCHEMA, passport=public_passport(get),
                  lifecycle={key: life[key] for key in ("compute_rate_usd_h", "controller_elapsed_s", "confirmed_deleted",
                                                      "compute_cost_upper_estimate_usd")},
                  end_timestamp_present="results/end-utc.txt" in contents,
                  corrupt_header_rejected="Negative corrupt header PASS" in get("worker.log"), corpora={})
    for corpus in INPUTS:
        raw = read_sums(get(corpus + "-input.txt"), [corpus])[corpus]
        archive = read_sums(get(corpus + "-archive.txt"), [corpus + ".aet", corpus + ".restored"])
        observations = [json.loads(line) for suffix in ("-ace.jsonl", "-nvcomp.jsonl")
                        for line in get(corpus + suffix).splitlines()]
        # All values are checked by verify(); only this explicit row allowlist is emitted.
        rows = [{key: value for key, value in row.items() if key in ROW_KEYS} for row in observations]
        record["corpora"][corpus] = {"input": raw, "ace_archive": archive[corpus + ".aet"],
                                     "cpu_restored": archive[corpus + ".restored"], "rows": rows}
    output.write_bytes((json.dumps(record, indent=2, ensure_ascii=True, allow_nan=False) + "\n").encode("ascii"))
    return canonical_sha256(record)


def verify_public(path, bench_sha=None):
    """Recompute the original qualified receipt report from allowlisted public observations."""
    record = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_json_fields)
    require(canonical_sha256(record) == PUBLIC_PROJECTION_SHA256, "public observation digest differs")
    require(record["schema"] == PUBLIC_SCHEMA and record["receipt_sha256"] == QUALIFIED_RECEIPT and
            record["codec_sha"] == CODEC_SHA and record["benchmark_sha"] == QUALIFIED_BENCH and
            (bench_sha is None or record["benchmark_sha"] == bench_sha), "public source pin differs")
    require(record["worker_status"] == 2 and record["post_measurement_telemetry_warning"] == END_TELEMETRY_ERROR and
            record["end_timestamp_present"] is False and record["corrupt_header_rejected"] is True,
            "public terminal telemetry or negative control differs")
    life = record["lifecycle"]
    rate, elapsed = life["compute_rate_usd_h"], life["controller_elapsed_s"]
    require(life["confirmed_deleted"] is True and type(rate) in (float, int) and 0 < rate <= 4.39 and
            type(elapsed) in (float, int) and elapsed > 0 and rate * elapsed / 3600 <= 15 and
            life["compute_cost_upper_estimate_usd"] == rate * elapsed / 3600, "public lifecycle differs")
    passport = record["passport"]
    require(passport["gpu_model"] == "NVIDIA H100 80GB HBM3" and
            set(passport["binary_sha256"]) == PUBLIC_BINARIES and
            all(is_digest(value) for value in passport["binary_sha256"].values()), "public machine or binary passport differs")
    require(set(record["corpora"]) == set(INPUTS), "public corpus set differs")
    rows = []
    for corpus in INPUTS:
        item = record["corpora"][corpus]
        rows.extend(summarize_rows(corpus, item["input"], item["ace_archive"], item["cpu_restored"], item["rows"]))
    return {"codec_sha": CODEC_SHA, "benchmark_sha": record["benchmark_sha"], "receipt_sha256": record["receipt_sha256"],
            "worker_status": record["worker_status"], "post_measurement_telemetry_warning": record["post_measurement_telemetry_warning"],
            "compute_cost_upper_estimate_usd": rate * elapsed / 3600, "rows": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path, nargs="?")
    parser.add_argument("lifecycle", type=Path, nargs="?")
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--public", type=Path, help="verify the published allowlisted observations")
    parser.add_argument("--output", type=Path, dest="output_option")
    parser.add_argument("--project-public", type=Path, help="write an allowlisted record from a qualified private receipt")
    parser.add_argument("--benchmark-sha")
    args = parser.parse_args()
    if args.project_public:
        if not (args.receipt and args.lifecycle) or args.public:
            parser.error("--project-public requires the qualified private receipt and lifecycle")
        print("Public projection SHA-256:", project_public(args.receipt, args.lifecycle, args.project_public))
        return
    output = args.output_option or args.output
    if output is None:
        parser.error("an output JSON path is required")
    if args.public:
        if args.receipt or args.lifecycle:
            parser.error("--public takes the published observation file only")
        report = verify_public(args.public, args.benchmark_sha)
    else:
        if not (args.receipt and args.lifecycle):
            parser.error("the private receipt and lifecycle are required")
        report = verify(args.receipt, args.lifecycle, args.benchmark_sha)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Verified {len(report['rows'])} GPU rows; withheld metrics are marked by their A/A flags.")


if __name__ == "__main__":
    main()
