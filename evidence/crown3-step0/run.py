#!/usr/bin/env python3
"""Collect a restartable, locked CROWN-3 grid using a single lzbench binary."""

import argparse
import csv
from hashlib import sha256
import io
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import time


INPUTS = {
    "silesia": (211_947_520, "a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2"),
    "devl-python": (16 * 1024**2, "941ccbd1"),
    "devl-x86": (16 * 1024**2, "3f42de70"),
    "devl-web": (8 * 1024**2, "85eb90e7"),
    "enwik8": (100_000_000, "2b49720ec4d78c3c9fabaee6e4179a5e997302b3a70029f30f2d582218c024a8"),
}
ROSTER = {
    **{f"aceapex_fast,{i}": f"aceapex dev 862714f fast -{i}" for i in range(1, 9)},
    **{f"misa77,{i}": f"misa77 0.9.0 -{i}" for i in range(1, 7)},
    **{f"misa77ec,{i}": f"misa77ec 0.9.0 -{i}" for i in range(11, 14)},
    **{f"lz4frame,{i}": f"lz4frame 1.11.0 -{i}" for i in (1, 9, 12)},
    **{f"zxc,{i}": f"zxc 1.0.0 -{i}" for i in (1, 3, 5)},
}
PHASES = ("Compression time in us", "Decompression time in us")
LOCK = "/run/lock/ovh-bench.lock"


def digest(path):
    fingerprint = sha256()
    with path.open("rb") as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b""):
            fingerprint.update(data)
    return fingerprint.hexdigest()


def input_path(work, corpus):
    return work / "inputs" / corpus


def identity(work, corpus):
    path = input_path(work, corpus)
    size, expected_hash = INPUTS[corpus]
    hashed = digest(path)
    if path.stat().st_size != size or not hashed.startswith(expected_hash):
        raise ValueError(f"{corpus}: input length or SHA-256 differs")
    return {"size": size, "input_sha256": hashed, "binary_sha256": digest(work / "lzbench/lzbench")}


def edge():
    return {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "loadavg": Path("/proc/loadavg").read_text().strip(),
            "nproc": int(subprocess.check_output(["nproc"], text=True).strip())}


def load_exceeds(sample):
    return float(sample["loadavg"].split()[0]) > 1.0


def benchmark(work, corpus, point):
    args = [str(work / "lzbench/lzbench"), "-x", "-I1", "-T1", "-b0", "-p3", "-o4",
            "-t1,1", "-i1,1", "-z", "-e" + point, str(input_path(work, corpus))]
    result = subprocess.run(args, text=True, capture_output=True, timeout=1800)
    if result.returncode or "ERROR" in (result.stdout + result.stderr).upper():
        raise ValueError(f"lzbench failed for {point}: {result.returncode} {result.stdout} {result.stderr}")
    rows = list(csv.DictReader(io.StringIO(result.stdout)))
    if len(rows) != 1:
        raise ValueError(f"{point}: expected one data row, received {result.stdout!r}")
    row = rows[0]
    if (row["Compressor name"] != ROSTER[point] or int(row["Original size"]) != INPUTS[corpus][0] or
            int(row["Compressed size"]) <= 0 or any(int(row[phase]) <= 0 for phase in PHASES)):
        raise ValueError(f"{point}: wrong result row {row}")
    return {"csv": result.stdout, "stderr": result.stderr,
            "bytes": int(row["Compressed size"]), "us": [int(row[phase]) for phase in PHASES]}


def observe(work, corpus, point):
    if os.sched_getaffinity(0) != {0}:
        raise ValueError("observation is not pinned to CPU0")
    start = edge()
    if load_exceeds(start):
        return {"status": "WAIT", "start": start}
    try:
        warm = benchmark(work, corpus, point)
        measured = benchmark(work, corpus, point)
        if warm["bytes"] != measured["bytes"]:
            raise ValueError("warm and measured archive lengths differ")
    except (ValueError, KeyError, subprocess.SubprocessError) as error:
        return {"status": "FAILED", "start": start, "end": edge(), "error": str(error)}
    end = edge()
    return {"status": "LOADED" if load_exceeds(end) else "CLEAN",
            "start": start, "end": end, "warm": warm, "sample": measured}


def records(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines()]


def append(path, row):
    with path.open("a") as stream:
        stream.write(json.dumps(row, separators=(",", ":")) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def observations(path):
    seen = {}
    for row in records(path):
        if row["status"] != "CLEAN":
            continue
        key = row["lane"], row["round"], row["point"]
        if key in seen or any(load_exceeds(row[boundary]) or row[boundary]["nproc"] != 1
                             for boundary in ("start", "end")):
            raise ValueError(f"invalid CLEAN receipt for {key}")
        seen[key] = row["sample"]
    return seen


def medians(rows):
    sizes = {row["bytes"] for row in rows}
    if len(rows) != 5 or len(sizes) != 1:
        raise ValueError("expected five matching archive sizes")
    return {"bytes": sizes.pop(), "c_us": median(row["us"][0] for row in rows),
            "d_us": median(row["us"][1] for row in rows)}


def aa_gate(samples):
    point = "lz4frame,1"
    lanes = [medians([samples[(lane, i, point)] for i in range(5)]) for lane in ("aa-a", "aa-b")]
    pairs = [sorted(row[phase] for row in lanes) for phase in ("c_us", "d_us")]
    if lanes[0]["bytes"] != lanes[1]["bytes"] or any(100 * upper > 102 * lower for lower, upper in pairs):
        raise ValueError(f"A/A exceeds 2% or stored bytes differ: {lanes}")
    return [(upper / lower - 1) * 100 for lower, upper in pairs]


def collect(work, corpus, expected_binary):
    initial = identity(work, corpus)
    if initial["binary_sha256"] != expected_binary:
        raise ValueError("binary differs from the frozen build")
    dest = work / "runs" / corpus
    dest.mkdir(parents=True, exist_ok=True)
    stamp = dest / "identity.json"
    if stamp.exists() and json.loads(stamp.read_text()) != initial:
        raise ValueError("corpus or binary identity changed")
    stamp.write_text(json.dumps(initial, indent=2) + "\n")
    raw = dest / "receipts.jsonl"
    done = observations(raw)

    def run(lane, round_id, point):
        key = lane, round_id, point
        while key not in done:
            args = ["flock", LOCK, "taskset", "-c", "0", sys.executable, __file__,
                    "observe", str(work), corpus, point]
            row = json.loads(subprocess.check_output(args, text=True))
            row.update(lane=lane, round=round_id, point=point)
            append(raw, row)
            if row["status"] == "FAILED":
                raise ValueError(row["error"])
            if row["status"] != "CLEAN":
                print(corpus, lane, round_id + 1, point, row["status"], flush=True)
                time.sleep(20)
                continue
            done[key] = row["sample"]
            return True
        return False

    for i in range(5):
        lanes = ("aa-a", "aa-b") if i % 2 == 0 else ("aa-b", "aa-a")
        for lane in lanes:
            run(lane, i, "lz4frame,1")
    c, d = aa_gate(done)
    print(f"{corpus} A/A PASS C {c:.3f}% D {d:.3f}%", flush=True)
    points = list(ROSTER)
    for i in range(5):
        shift = i * 7 % len(points)
        order = points[shift:] + points[:shift]
        if i % 2:
            order.reverse()
        for point in order:
            if run("grid", i, point):
                count = sum(lane == "grid" for lane, _, _ in done)
                print(f"{corpus} {count}/{5 * len(points)} {point}", flush=True)
    if identity(work, corpus) != initial:
        raise ValueError("post-run corpus or binary identity changed")
    print(f"{corpus} complete", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("collect", "observe"))
    parser.add_argument("work", type=Path)
    parser.add_argument("args", nargs="+")
    args = parser.parse_args()
    work = args.work.resolve()
    if args.phase == "observe":
        print(json.dumps(observe(work, *args.args)))
        return
    expected_binary = args.args[0]
    for corpus in args.args[1:]:
        collect(work, corpus, expected_binary)


if __name__ == "__main__":
    main()
