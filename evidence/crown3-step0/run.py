#!/usr/bin/env python3
"""Collect a restartable, locked CROWN-3 grid using a single lzbench binary."""

import argparse
import csv
from datetime import datetime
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
LONG_NS = 300_000_000_000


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


def foreign_top():
    with subprocess.Popen(["top", "-b", "-d", "0.3", "-n", "2", "-w", "180", "-o", "+%CPU"],
                          env={**os.environ, "LC_ALL": "C"}, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True) as process:
        output, error = process.communicate(timeout=10)
        if process.returncode:
            raise ValueError(f"boundary top failed: {error}")
        own = {os.getpid(), os.getppid(), process.pid}
    lines = output.splitlines()
    headers = [i for i, line in enumerate(lines) if {"PID", "%CPU", "COMMAND"} <= set(line.split())]
    if len(headers) != 2:
        raise ValueError("could not identify the instantaneous top frame")
    header = lines[headers[-1]].split()
    pid_col, cpu_col, name_col = (header.index(field) for field in ("PID", "%CPU", "COMMAND"))
    foreign = []
    for fields in (line.split() for line in lines[headers[-1] + 1:]):
        if len(fields) <= max(pid_col, cpu_col, name_col) or not fields[pid_col].isdigit():
            continue
        pid, cpu = int(fields[pid_col]), float(fields[cpu_col])
        if pid not in own and cpu > 10:
            foreign.append({"pid": pid, "cpu_pct": cpu, "comm": " ".join(fields[name_col:])})
    return foreign


def edge():
    sample = {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
              "loadavg": Path("/proc/loadavg").read_text().strip(),
              "nproc": int(subprocess.check_output(["nproc"], text=True).strip())}
    sample["top_foreign_gt10"] = foreign_top()
    return sample


def load_exceeds(sample):
    return float(sample["loadavg"].split()[0]) > 1.0


def long_start_ok(sample):
    return float(sample["loadavg"].split()[0]) < 0.3 and sample["top_foreign_gt10"] == []


def is_long(row):
    if "duration_ns" in row:
        return row["duration_ns"] > LONG_NS
    if "end" not in row:
        return False
    first, last = (datetime.strptime(row[key]["utc"], "%Y-%m-%dT%H:%M:%SZ") for key in ("start", "end"))
    return (last - first).total_seconds() > 300


def legacy_long(row):
    return is_long(row) and any("top_foreign_gt10" not in row[boundary] for boundary in ("start", "end"))


def admits(row):
    start, end = row["start"], row["end"]
    if is_long(row):
        return not legacy_long(row) and long_start_ok(start) and end["top_foreign_gt10"] == []
    return not load_exceeds(start) and not load_exceeds(end)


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


def observe(work, corpus, point, long_expected=False):
    if os.sched_getaffinity(0) != {0}:
        raise ValueError("observation is not pinned to CPU0")
    start = edge()
    if load_exceeds(start) or (long_expected and not long_start_ok(start)):
        return {"status": "WAIT", "start": start, "expected_long": long_expected}
    begun = time.monotonic_ns()
    try:
        warm = benchmark(work, corpus, point)
        measured = benchmark(work, corpus, point)
        if warm["bytes"] != measured["bytes"]:
            raise ValueError("warm and measured archive lengths differ")
    except (ValueError, KeyError, subprocess.SubprocessError) as error:
        return {"status": "FAILED", "start": start, "end": edge(), "error": str(error)}
    duration = time.monotonic_ns() - begun
    row = {"start": start, "end": edge(), "duration_ns": duration, "expected_long": long_expected,
           "warm": warm, "sample": measured}
    row["status"] = "CLEAN" if admits(row) else "LOADED"
    return row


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
        if row["status"] != "CLEAN" or legacy_long(row):
            continue
        key = row["lane"], row["round"], row["point"]
        if key in seen or not admits(row) or any(row[boundary]["nproc"] != 1 for boundary in ("start", "end")):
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
    long_points = {row["point"] for row in records(raw) if is_long(row)}
    if corpus == "silesia":
        long_points.update(f"aceapex_fast,{i}" for i in range(5, 9))

    def run(lane, round_id, point):
        key = lane, round_id, point
        while key not in done:
            args = ["flock", LOCK, "taskset", "-c", "0", sys.executable, __file__,
                    "observe", str(work), corpus, point]
            if point in long_points:
                args.append("long")
            row = json.loads(subprocess.check_output(args, text=True))
            row.update(lane=lane, round=round_id, point=point)
            append(raw, row)
            if is_long(row):
                long_points.add(point)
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
        corpus, point, *hint = args.args
        print(json.dumps(observe(work, corpus, point, hint == ["long"])))
        return
    expected_binary = args.args[0]
    for corpus in args.args[1:]:
        collect(work, corpus, expected_binary)


if __name__ == "__main__":
    main()
