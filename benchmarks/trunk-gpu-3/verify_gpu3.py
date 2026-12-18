#!/usr/bin/env python3
"""Verify the single H100 profile grid and produce an allowlisted P1 projection."""

import argparse
import csv
from datetime import datetime
import hashlib
import io
import json
import math
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "trunk-gpu"))
from verify_gpu_receipt import (CPU_RANGES, INPUTS, ROW_KEYS, check_row, is_digest,
                                read_sums, require, unique_json_fields, unpack)


PIN = "90f1879e90b5d2d46bc6076fc5f1bd6037d92878"
ZSTD_PIN = "916e8e70b33317d469a41ee837e47317807815c8"
SCHEMA = "hw-trunk-gpu-3-public-v1"
INPUT_BYTES = {"chr1.fa": 253935557, "clean.fastq": 1339040170}
SHORT_NAMES = {"chr1.fa": "chr1", "clean.fastq": "fastq"}
BLOCKS = {"1m": 1048576, "64k": 65536, "16k": 16384}
PROFILES = tuple(f"{profile}_{size}" for profile in ("zstd", "open") for size in BLOCKS)
ACE_FULL = tuple(f"aceapex-{mode}-{check}" for mode in ("vram", "pinned-h2d-decode")
                 for check in ("verified", "unverified"))
ACE_RANGE = ("aceapex-range-4096", "aceapex-range-65536")
NV_FULL = tuple(f"nvcomp-{codec}-{mode}" for codec in ("zstd", "lz4", "ans")
                for mode in ("vram", "pinned-h2d-decode"))
BINARIES = {"aceapex", "arch3_gpu", "trunk_nv_gpu", "libaceapex_gpu.so.1", "libnvcomp.so.5"}
HARNESS = {"arch3_gpu.cu", "trunk_gpu_common.cuh", "trunk_nv_gpu.cu", "build_gpu.sh",
           "encode_archives.sh", "validate_archives.py", "worker.sh"}
ENCODERS = {
    "zstd_1m": "c --level 12 --threads 1",
    "zstd_64k": "c --level 12 --threads 1 --ra",
    "zstd_16k": "ACEAPEX_BS=16384 LIT_CHUNK=65536 FSE_CHUNK=4096 c --level 12 --threads 1",
    "open_1m": "AX_PROFILE=open c --level 12 --threads 1",
    "open_64k": "c --level 12 --threads 1 --ra-gpu",
    "open_16k": "AX_PROFILE=open ACEAPEX_BS=16384 LIT_CHUNK=65536 FSE_CHUNK=4096 c --level 12 --threads 1",
}
ARCHIVE_KEYS = {"type", "corpus", "input_bytes", "input_sha256", "profile", "variant", "archive",
                "archive_bytes", "archive_sha256", "format_version", "block_bytes", "blocks",
                "archive_metadata_bytes", "payload_bytes", "header_xxh3_le_hex", "streams",
                "output_bytes", "output_sha256", "byte_equal"}


def reject_constant(value):
    raise ValueError(f"nonfinite JSON value: {value}")


def load_json(text):
    return json.loads(text, object_pairs_hook=unique_json_fields, parse_constant=reject_constant)


def load_lines(text):
    return [load_json(line) for line in text.splitlines()]


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=True, allow_nan=False) + "\n",
                    encoding="utf-8", newline="\n")


def public_json_text(record):
    """Keep every sample yet use short sample rows so GitHub P1 anchors render."""
    pretty = json.dumps(record, indent=2, ensure_ascii=True, allow_nan=False)
    pattern = re.compile(r'^([ ]*"samples_ms": )(\[\n(?:[ ]+[0-9.eE+-]+,?\n)+[ ]+\])', re.MULTILINE)

    def compact(match):
        prefix = match[1]
        indent = " " * (len(prefix) - len(prefix.lstrip()))
        values = [json.dumps(value, allow_nan=False) for value in json.loads(match[2])]
        rows = [", ".join(values[i:i + 8]) for i in range(0, len(values), 8)]
        return prefix + "[\n" + (",\n".join(indent + "  " + row for row in rows)) + "\n" + indent + "]"

    text, count = pattern.subn(compact, pretty)
    require(count == 84, "unexpected timing-array inventory in public projection")
    require(len(text.encode("utf-8")) < 1_000_000, "public projection too large for line-linked review")
    return text + "\n"


def verify_lifecycle(life, receipt_digest):
    require(life.get("receipt_sha256") == receipt_digest and life.get("confirmed_deleted") is True
            and life.get("last_stage") == "complete", "receipt or provider deletion unconfirmed")
    rate, elapsed = life["compute_rate_usd_h"], life["controller_elapsed_s"]
    require(type(rate) in (float, int) and 0 < rate <= 4.39 and type(elapsed) in (float, int)
            and math.isfinite(elapsed) and elapsed > 0, "invalid controller budget passport")
    cost = rate * elapsed / 3600
    require(cost <= 15 and math.isclose(life["compute_cost_upper_estimate_usd"], cost, rel_tol=1e-9),
            "compute budget exceeded or cost differs")
    return {"compute_rate_usd_h": rate, "controller_elapsed_s": elapsed,
            "compute_cost_upper_estimate_usd": cost, "confirmed_deleted": True}


def check_archive(row, corpus, variant):
    profile, block_name = variant.split("_")
    block = BLOCKS[block_name]
    raw = INPUT_BYTES[corpus]
    require(set(row) == ARCHIVE_KEYS and row["type"] == "archive" and row["corpus"] == SHORT_NAMES[corpus]
            and row["profile"] == profile and row["variant"] == variant and
            row["archive"] == f"{SHORT_NAMES[corpus]}.{variant}.aet", "archive grid identity differs")
    require(row["input_bytes"] == row["output_bytes"] == raw and
            row["input_sha256"] == row["output_sha256"] == INPUTS[corpus] and row["byte_equal"] is True,
            "CPU byte restoration differs")
    require(type(row["archive_bytes"]) is int and row["archive_bytes"] > 0 and is_digest(row["archive_sha256"]),
            "invalid stored archive identity")
    blocks = (raw + block - 1) // block
    require(row["format_version"] == 2 and row["block_bytes"] == block and row["blocks"] == blocks and
            row["archive_metadata_bytes"] == 68 + 64 * blocks and
            row["archive_bytes"] == row["archive_metadata_bytes"] + row["payload_bytes"],
            "invalid v2 profile geometry or stored size")
    require(re.fullmatch(r"[0-9a-f]{16}", row["header_xxh3_le_hex"]) is not None, "invalid XXH3 header")
    streams = row["streams"]
    require(set(streams) == {"lit", "off", "len", "cmd"}, "stream inventory differs")
    for stream in streams.values():
        require(set(stream) == {"stored_bytes", "decoded_bytes", "chunk_bytes", "chunks"} and
                all(type(stream[k]) is int and stream[k] >= 0 for k in ("stored_bytes", "decoded_bytes")) and
                (stream["chunk_bytes"] is None or type(stream["chunk_bytes"]) is int and stream["chunk_bytes"] > 0) and
                all(type(n) is int and n > 0 for n in stream["chunks"].values()), "invalid stream passport")
    require(sum(s["stored_bytes"] for s in streams.values()) == row["payload_bytes"], "stream bytes differ")
    literals = set(streams["lit"]["chunks"])
    tokens = set().union(*(streams[name]["chunks"] for name in ("off", "len", "cmd")))
    allowed = ({"mode2", "mode3"}, {"raw", "rans"}) if profile == "open" else (
        {"mode0", "mode1", "raw", "zstd"}, {"raw", "zstd"})
    require(literals and literals <= allowed[0] and tokens <= allowed[1], "encoded stream profile differs")
    if block < BLOCKS["1m"]:
        require(streams["lit"]["chunk_bytes"] == 65536 and all(
            not streams[name]["decoded_bytes"] or streams[name]["chunk_bytes"] == 4096
            for name in ("off", "len", "cmd")), "explicit region profile chunks differ")


def check_mutations(rows, archive):
    stored = archive["archive_bytes"]
    start = max(archive["archive_metadata_bytes"], stored // 2)
    require(start < stored and len(rows) == 22, "mutation inventory differs")
    counts = {mode: {} for mode in ("verified", "unverified")}
    for i, row in enumerate(rows):
        require(set(row) == {"kind", "offset", "xor_mask", "plan_error", "verified", "unverified"},
                "mutation fields differ")
        kind = ("magic", "xxh3")[i] if i < 2 else "payload"
        offset = (0, 28)[i] if i < 2 else start + (stored - start - 1) * (i - 2) // 19
        mask = 1 if i < 2 else 1 << (i % 8)
        require((row["kind"], row["offset"], row["xor_mask"]) == (kind, offset, mask), "mutation trace differs")
        plan_error = row["plan_error"]
        require(plan_error in (0, -2), "mutated plan transport failure")
        for mode, totals in counts.items():
            result = row[mode]
            outcome = result["outcome"]
            if plan_error:
                require(result == {"outcome": "plan_rejected"}, "invalid plan rejection outcome")
            else:
                require(set(result) == {"outcome", "rc", "status"}, "mutation status absent")
                rc, status = result["rc"], result["status"]
                if outcome == "status_rejected":
                    require(rc == -9 and type(status) is int and status > 0, "invalid content rejection")
                else:
                    require(outcome in ("identical", "wrong_bytes") and rc == status == 0,
                            "invalid successful mutation outcome")
            require(mode != "verified" or outcome != "wrong_bytes", "verified damaged archive returned wrong bytes")
            totals[outcome] = totals.get(outcome, 0) + 1
        if i == 0:
            require(plan_error == -2, "magic negative control not rejected")
        if i == 1:
            require(plan_error == 0 and row["verified"]["outcome"] == "status_rejected" and
                    row["verified"]["status"] & 16 and row["unverified"]["outcome"] == "identical",
                    "XXH3 toggle control differs")
    return counts


def checked_rows(corpus, archive, rows, ace=True):
    expected = (*ACE_FULL, *ACE_RANGE) if ace else NV_FULL
    require(len(rows) == len(expected) and all(set(row) == ROW_KEYS for row in rows), "GPU row inventory differs")
    by_path = {row["path"]: row for row in rows}
    require(set(by_path) == set(expected), "missing or duplicate timing paths")
    raw = {"bytes": INPUT_BYTES[corpus], "sha256": INPUTS[corpus]}
    shared = {"bytes": archive["archive_bytes"], "sha256": archive["archive_sha256"]} if ace else {}
    result = []
    for path in expected:
        row = by_path[path]
        width = int(path.rsplit("-", 1)[1]) if path in ACE_RANGE else 0
        item = check_row(row, raw, shared, path, width)
        if width:
            require(row["output_sha256"] == CPU_RANGES[(corpus, width)], "CPU/GPU range trace output SHA differs")
        item.update(corpus=corpus, input_sha256=raw["sha256"], profile=archive["variant"] if ace else "-".join(path.split("-")[:2]))
        result.append(item)
    if not ace:
        for codec in ("zstd", "lz4", "ans"):
            a, b = [by_path[f"nvcomp-{codec}-{mode}"] for mode in ("vram", "pinned-h2d-decode")]
            require((a["archive_sha256"], a["stored_bytes"]) == (b["archive_sha256"], b["stored_bytes"]),
                    "comparator archive identity differs between modes")
    return result


def read_binary_hashes(text, expected):
    hashes = {}
    for line in text.splitlines():
        fields = line.split()
        if len(fields) == 2 and is_digest(fields[0]):
            name = Path(fields[1]).name
            require(name in expected and name not in hashes, "unexpected binary or source digest")
            hashes[name] = fields[0]
    require(set(hashes) == expected, "missing binary or harness source identity")
    return hashes


def observed_build_flags(get):
    # The measured build log includes Makefile-expanded flags. Publish only
    # the fixed command fragments verified below, with the build root abstracted.
    log = re.sub(r"/root/trunk-gpu-3\.[A-Za-z0-9._-]+/build", "<build>", get("worker.log"))
    commands = (
        "g++ -std=c++17 -O3 -march=native -funroll-loops -DACEAPEX_CLI -DAX_BWT -Ithird_party/libsais/include -I<build>/zstd-src/lib -Isrc -c",
        "g++ -std=c++17 -O2 -march=native -Ithird_party/libsais/include -c",
        "cc -O3 -march=native -Ithird_party/libsais/include -c",
        "cc -O3 -march=native -I<build>/zstd-src/lib -I<build>/zstd-src/lib/common -c",
        "-lpthread build/zstd/libzstd.a",
        "nvcc -std=c++17 -O3 -arch=sm_90 -Isrc -shared -Xcompiler -fPIC -Xlinker -soname=libaceapex_gpu.so.1",
        "-DACEAPEX_GPU_NVCOMP -I<build>/nvcomp/nvidia/libnvcomp/include -L<build>/nvcomp/nvidia/libnvcomp/lib64 -l:libnvcomp.so.5 -lzstd",
    )
    require(all(command in log for command in commands), "measured compile flags differ")
    return list(commands)


def passport(get):
    records = list(csv.reader(io.StringIO(get("gpu.csv")), skipinitialspace=True))
    require(len(records) == 2 and len(records[1]) == 6 and records[1][0] == "NVIDIA H100 80GB HBM3", "unexpected GPU hardware")
    model, driver, sm, memory_clock, memory, power = records[1]
    require(re.fullmatch(r"\d+(?:\.\d+)+", driver) is not None, "invalid GPU driver")

    def value(text, suffix, optional=False):
        if optional and text in ("N/A", "[N/A]", "[Not Supported]"):
            return None
        require(text.endswith(suffix), "unexpected GPU telemetry unit")
        n = float(text.removesuffix(suffix))
        require(math.isfinite(n) and n > 0, "invalid GPU telemetry")
        return n

    cpu = dict(line.split(":", 1) for line in get("cpu.txt").splitlines() if ":" in line)
    cpu_model = cpu["Model name"].strip()
    require(re.fullmatch(r"[A-Za-z0-9() .+_@-]+", cpu_model) is not None, "invalid CPU model")
    build = get("build-versions.txt")
    require(f"aceapex_commit={PIN}" in build and f"zstd_commit={ZSTD_PIN}" in build and
            "nvcomp_version=5.3.0.16" in build, "dependency source pin differs")
    version = re.search(r"^aceapex_version=([0-9.]+)$", build, re.MULTILINE)
    compiler = re.search(r"^g\+\+ \(Ubuntu [0-9a-zA-Z .~+_-]+\) ([0-9.]+)$", build, re.MULTILINE)
    cuda = re.search(r"^Cuda compilation tools, release [\d.]+, V([\d.]+)$", build, re.MULTILINE)
    zstd = re.search(r"^libzstd-dev:amd64\s+([0-9a-zA-Z.+:~\-]+)$", build, re.MULTILINE)
    ssl = re.search(r"^libssl-dev:amd64\s+([0-9a-zA-Z.+:~\-]+)$", build, re.MULTILINE)
    require(all(match is not None for match in (version, compiler, cuda, zstd, ssl)), "missing compiler/version passport")
    flags = [line for line in build.splitlines() if line.startswith(("CPU archive flags:", "GPU flags:", "GPU plan flags:"))]
    require(len(flags) == 3 and "NO_VERIFY=2 unverified" in flags[2] and "flags=0 verified" in flags[2], "missing decode flags")
    for name in ("start-utc.txt", "end-utc.txt"):
        datetime.fromisoformat(get(name).strip().replace("Z", "+00:00"))
    result = {"gpu_model": model, "driver_version": driver, "max_sm_mhz": value(sm, " MHz", optional=True),
              "max_memory_mhz": value(memory_clock, " MHz", optional=True), "memory_mib": value(memory, " MiB"),
              "power_limit_w": value(power, " W", optional=True), "cpu_model": cpu_model, "cpu_architecture": cpu["Architecture"].strip(),
              "cpu_logical_count": int(cpu["CPU(s)"].strip()), "aceapex_version": version.group(1),
              "compiler_version": compiler.group(1), "cuda_compiler_version": cuda.group(1),
              "system_zstd_version": zstd.group(1), "system_openssl_version": ssl.group(1),
              "encoder_zstd_commit": ZSTD_PIN, "nvcomp_version": "5.3.0.16", "binary_sha256": read_binary_hashes(build, BINARIES),
              "harness_sha256": read_binary_hashes(get("harness-sha256.txt"), HARNESS),
              "encoder_profiles": ENCODERS, "encoder_threads": 1, "nvcomp_chunk_bytes": 65536,
              "gpu_architecture": "sm_90", "full_verified_flag": 0, "full_no_verify_flag": 2,
              "range_global_verification": False, "build_flags": flags,
              "start_utc": get("start-utc.txt").strip(), "end_utc": get("end-utc.txt").strip()}
    kernel = get("kernel.txt").strip()
    affinity = re.search(r"^Cpus_allowed_list:\s*([0-9,-]+)$", get("cpu.txt"), re.MULTILINE)
    quota = re.search(r"^(max|[0-9]+) ([0-9]+)$", get("cpu.txt"), re.MULTILINE)
    require(re.fullmatch(r"Linux [A-Za-z0-9._+-]+ x86_64 GNU/Linux", kernel) is not None and affinity and quota,
            "missing host kernel, CPU affinity or quota passport")
    result.update(kernel=kernel, cpu_allowed_list=affinity.group(1), cpu_max=quota.group(0),
                  resolved_compile_flags=observed_build_flags(get))
    end = list(csv.reader(io.StringIO(get("gpu-end.csv")), skipinitialspace=True))
    result["end_clocks_mhz"] = None
    if len(end) == 2 and len(end[1]) == 6 and end[1][:2] == records[1][:2]:
        try:
            result["end_clocks_mhz"] = {"sm": value(end[1][2], " MHz", optional=True), "memory": value(end[1][3], " MHz", optional=True)}
        except ValueError:
            pass
    return result


def smoke_pass(get):
    for profile in PROFILES:
        require(get(f"smoke-{profile}-ace.txt").strip() == "GPU_SMOKE_PASS", "missing or failed GPU smoke gate")
    rows = load_lines(get("smoke-nvcomp.jsonl"))
    require(len(rows) == len(NV_FULL) and {r["path"] for r in rows} == set(NV_FULL) and
            all(r["byte_equal"] is True for r in rows), "missing or failed comparator smoke gate")
    return True

def summarize(record, benchmark_sha=None):
    require(record["schema"] == SCHEMA and record["codec_sha"] == PIN and is_digest(record["receipt_sha256"]) and
            re.fullmatch(r"[0-9a-f]{40}", record["benchmark_sha"]) is not None and
            (benchmark_sha is None or record["benchmark_sha"] == benchmark_sha) and record["worker_status"] == 0,
            "wrong or incomplete GPU source")
    life = record["lifecycle"]
    verify_lifecycle({**life, "receipt_sha256": record["receipt_sha256"], "last_stage": "complete"}, record["receipt_sha256"])
    p = record["passport"]
    require(p["gpu_model"] == "NVIDIA H100 80GB HBM3" and p["encoder_zstd_commit"] == ZSTD_PIN and
            p["encoder_profiles"] == ENCODERS and p["nvcomp_version"] == "5.3.0.16" and p["full_verified_flag"] == 0 and
            p["full_no_verify_flag"] == 2 and p["range_global_verification"] is False and
            set(p["binary_sha256"]) == BINARIES and set(p["harness_sha256"]) == HARNESS and
            all(is_digest(h) for h in (*p["binary_sha256"].values(), *p["harness_sha256"].values())), "invalid public passport")
    require(record["smoke_pass"] is True and record["cpu_post_identity_pass"] is True and
            set(record["corpora"]) == set(INPUTS), "missing correctness gates or corpora")
    rows, mutations = [], []
    for corpus in INPUTS:
        item = record["corpora"][corpus]
        require(item["input"] == {"bytes": INPUT_BYTES[corpus], "sha256": INPUTS[corpus]} and
                set(item["profiles"]) == set(PROFILES), "input or profile inventory differs")
        for variant in PROFILES:
            profile = item["profiles"][variant]
            archive = profile["archive"]
            check_archive(archive, corpus, variant)
            rows.extend(checked_rows(corpus, archive, profile["rows"]))
            mutations.append({"corpus": corpus, "profile": variant, **check_mutations(profile["mutations"], archive)})
        rows.extend(checked_rows(corpus, {}, item["nvcomp"], ace=False))
    require(len(rows) == 84 and len(mutations) == 12, "incomplete GPU comparison")
    return {"codec_sha": PIN, "benchmark_sha": record["benchmark_sha"], "receipt_sha256": record["receipt_sha256"],
            "compute_cost_upper_estimate_usd": life["compute_cost_upper_estimate_usd"], "rows": rows, "corruption": mutations}


def project(receipt, lifecycle, benchmark_sha):
    digest = hashlib.sha256(receipt.read_bytes()).hexdigest()
    life = verify_lifecycle(load_json(lifecycle.read_text(encoding="utf-8")), digest)
    files = unpack(receipt)
    get = lambda name: files["results/" + name]
    state = load_json(get("state.json"))
    p = passport(get)
    require(get("archive-recheck.txt").strip() == "PASS: 12 archive SHA-256 identities unchanged", "missing CPU post-GPU identity check")
    cpu = load_lines(get("cpu-validation.jsonl"))
    require(cpu[0] == {"type": "passport", "smoke": False, "ace_sha256": p["binary_sha256"]["aceapex"]} and
            cpu[-1] == {"type": "complete", "archives": 12} and len(cpu) == 16, "CPU validation receipt incomplete")
    inputs = cpu[1:3]
    archives = {(row["corpus"], row["variant"]): row for row in cpu[3:-1]}
    require(len(archives) == 12, "duplicate CPU archive row")
    volume_lines = get("volume-input-digests.txt").splitlines()
    require(volume_lines[:2] == ["chr1.fa: OK", "clean.fastq: OK"], "volume SHA check absent")
    volume = read_sums("\n".join(volume_lines[2:6]), list(INPUTS))
    record = {"schema": SCHEMA, "codec_sha": state["codec_sha"], "benchmark_sha": state["benchmark_sha"],
              "worker_status": state["status"], "receipt_sha256": digest, "passport": p, "lifecycle": life,
              "smoke_pass": smoke_pass(get), "cpu_post_identity_pass": True, "corpora": {}}
    for corpus, row in zip(INPUTS, inputs):
        require(row == {"type": "input", "corpus": SHORT_NAMES[corpus], "input_bytes": INPUT_BYTES[corpus],
                        "input_sha256": INPUTS[corpus]}, "CPU input identity differs")
        require(volume[corpus] == {"bytes": INPUT_BYTES[corpus], "sha256": INPUTS[corpus]}, "volume input differs")
        item = {"input": volume[corpus], "profiles": {}, "nvcomp": load_lines(get(f"{corpus}-nvcomp.jsonl"))}
        for variant in PROFILES:
            item["profiles"][variant] = {"archive": archives[SHORT_NAMES[corpus], variant],
                "rows": load_lines(get(f"{corpus}-{variant}-ace.jsonl")),
                "mutations": load_lines(get(f"{corpus}-{variant}-corruption.jsonl"))}
        record["corpora"][corpus] = item
    summarized = summarize(record, benchmark_sha)
    return record, summarized


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt", type=Path, nargs="?")
    parser.add_argument("lifecycle", type=Path, nargs="?")
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--benchmark-sha")
    parser.add_argument("--project-public", type=Path)
    parser.add_argument("--public", type=Path)
    args = parser.parse_args()
    if args.public:
        require(args.output is None and args.lifecycle is None and args.receipt is not None,
                "use --public FILE OUTPUT")
        summarized = summarize(load_json(args.public.read_text(encoding="utf-8")), args.benchmark_sha)
        output = args.receipt
    else:
        require(args.receipt and args.lifecycle and args.output, "private receipt, lifecycle and output required")
        record, summarized = project(args.receipt, args.lifecycle, args.benchmark_sha)
        if args.project_public:
            args.project_public.write_text(public_json_text(record), encoding="utf-8", newline="\n")
        output = args.output
    write_json(output, summarized)
    print(f"Verified {len(summarized['rows'])} GPU cells, 12 corruption-control groups, provider deletion and cost.")


if __name__ == "__main__":
    main()
