#!/usr/bin/env python3
"""Locked, resumable C-Blosc2 Blizz comparison. Each receipt retains raw batches."""

import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import json
from pathlib import Path
import re
from statistics import median
import os
import subprocess
import sys
import time


MODES = {
    1: ["blizz", "blizz:256k"],
    2: ["blizz", "blizz:256k"],
    5: ["blizz", "blosclz:256k:shuffle", "lz4:256k:shuffle"],
}
ANCHORS = ["seed0-1MiB-u16", "terrain-4MiB-i16-old"]
NEGATIVE_MODES = ["lz4:1k:shuffle", "lz4:256k:shuffle"]
LEVELS = [1, 2, 5]
LOAD_LIMIT = 1.0
AA_LIMIT_PCT = 3.0
MAX_LOADED_ATTEMPTS = 3
BATCH_MS = {"aa": 100, "negative": 100, "grid": 20}
LOCK = Path.home() / "yasha-context/tools/bench-lock"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def append_json(path, record):
    with path.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(record, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


def read_inputs(work):
    obj = json.loads((work / "inputs.json").read_text(encoding="utf-8"))
    rows = obj["inputs"]
    require(isinstance(rows, list) and len(rows) == 5, "expected five 16-bit manifest inputs")
    by_id = {}
    for row in rows:
        name = Path(row["file"])
        require(not name.is_absolute() and ".." not in name.parts, "invalid manifest input filename")
        require(row["id"] not in by_id and row["typesize"] == 2, "invalid input identity")
        require(type(row["bytes"]) is int and row["bytes"] > 0 and row["bytes"] % row["typesize"] == 0,
                "invalid input size")
        require(re.fullmatch(r"[0-9a-f]{64}", row["sha256"]) is not None, "invalid input digest")
        by_id[row["id"]] = row
    require(all(anchor in by_id for anchor in ANCHORS), "missing A/A anchor")
    return by_id


def input_path(work, item):
    return work / "inputs" / item["file"]


def bench_environment(work, phase):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("BLOSC") and k not in ("BLIZZ_BENCH_BATCH_MS", "BLIZZ_BENCH_VERIFY_ONLY")}
    env["LC_ALL"] = "C"
    env["LD_LIBRARY_PATH"] = str(work / "build/blosc")
    env["BLIZZ_BENCH_BATCH_MS"] = str(BATCH_MS[phase])
    return env


def check_identity(work, inputs):
    binary = work / "bench"
    library = (work / "build/blosc/libblosc2.so").resolve(strict=True)
    binary_digest = sha256(binary)
    library_digest = sha256(library)
    linked = subprocess.check_output(["ldd", str(binary)], env=bench_environment(work, "grid"), text=True)
    match = re.search(r"^\s*libblosc2\.so\S*\s+=>\s+(\S+)", linked, re.MULTILINE)
    require(match is not None and Path(match.group(1)).resolve(strict=True) == library,
            "bench links a different libblosc2")
    for item in inputs.values():
        path = input_path(work, item)
        require(path.stat().st_size == item["bytes"] and sha256(path) == item["sha256"],
                f"input identity changed: {item['id']}")
    identity = {
        "manifest_sha256": sha256(work / "inputs.json"),
        "binary_sha256": {"bench": binary_digest, "libblosc2": library_digest},
        "linked_library": str(library),
        "runner_sha256": sha256(Path(__file__)),
        "inputs": {name: {"bytes": item["bytes"], "sha256": item["sha256"]} for name, item in inputs.items()},
        "load_limit": LOAD_LIMIT, "aa_limit_pct": AA_LIMIT_PCT,
        "max_loaded_attempts": MAX_LOADED_ATTEMPTS, "batch_ms": BATCH_MS,
    }
    passport = work / "passport.json"
    require(passport.is_file(), "missing preregistered passport")
    registered = json.loads(passport.read_text(encoding="utf-8"))
    values = registered["binary_sha256"]
    require(all(values[k] == identity["binary_sha256"][k] for k in ("bench", "libblosc2")),
            "binary SHA-256 differs from passport")
    require(registered["inputs_sha256"] == identity["manifest_sha256"] and
            registered["runner_source_sha256"] == identity["runner_sha256"],
            "manifest or runner SHA-256 differs from passport")
    identity["passport_sha256"] = sha256(passport)
    path = work / "runner-identity.json"
    if path.exists():
        require(json.loads(path.read_text(encoding="utf-8")) == identity,
                "resumed work has different benchmark identity")
    else:
        with path.open("x", encoding="utf-8", newline="\n") as f:
            json.dump(identity, f, sort_keys=True, indent=2)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())


def boundary():
    freq = Path("/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq")
    try:
        khz = int(freq.read_text().strip())
    except (OSError, ValueError):
        khz = None
    nproc = int(subprocess.check_output(["nproc"], text=True).strip())
    return {"utc": datetime.now(timezone.utc).isoformat(),
            "load1": float(Path("/proc/loadavg").read_text().split()[0]),
            "nproc": nproc, "freq_khz": khz}


def validate_bench(result, item, level, modes, phase):
    require(result["input_bytes"] == item["bytes"] and result["typesize"] == item["typesize"] and
            result["clevel"] == level and result["threads"] == 1 and result["verify_only"] is False,
            "benchmark result identity mismatch")
    require(result["warm_min_ns"] >= 250_000_000 and result["batch_min_ns"] == BATCH_MS[phase] * 1_000_000,
            "benchmark timing boundary mismatch")
    require(len(result["lanes"]) == len(modes), "missing benchmark lane")
    for index, (lane, mode) in enumerate(zip(result["lanes"], modes)):
        require(lane["mode"] == mode and lane["index"] == index and lane["byte_equal"] is True and
                lane["deterministic"] is True, "benchmark lane identity or roundtrip mismatch")
        require(0 < lane["stored_bytes"] <= item["bytes"] + 64 and 0 < lane["actual_block"] <= item["bytes"],
                "invalid stored chunk geometry")
        if mode in ("blizz", "blizz:256k"):
            require(lane["actual_block"] == (262144 if mode.endswith(":256k") else 131072) and
                    lane["block_requested"] == (262144 if mode.endswith(":256k") else 0) and
                    isinstance(lane["blizz"], dict), "Blizz geometry/tag inventory differs")
        require(len(lane["warm_ns"]) == len(lane["warm_calls"]) == 2 and
                all(n >= 250_000_000 for n in lane["warm_ns"]) and all(n > 0 for n in lane["warm_calls"]),
                "insufficient warmup")
        require(len(lane["rounds"]) == 5, "missing timing repeats")
        for row in lane["rounds"]:
            require(len(row) == 4 and all(type(n) is int and n > 0 for n in row) and
                    row[0] >= result["batch_min_ns"] and row[2] >= result["batch_min_ns"], "invalid raw batch")


def run_inner(work, payload):
    phase = payload["phase"]
    item = read_inputs(work)[payload["input_id"]]
    path = input_path(work, item)
    result = None
    error = None
    start = boundary()
    if start["load1"] > LOAD_LIMIT:
        status = "WAIT"
        end = boundary()
    else:
        try:
            command = ["taskset", "-c", "0", str(work / "bench"), str(path), str(item["typesize"]),
                       str(payload["clevel"]), *payload["modes"]]
            proc = subprocess.run(command, env=bench_environment(work, phase), capture_output=True,
                                  text=True, timeout=600, check=False)
            end = boundary()
            if proc.stderr.strip():
                print(proc.stderr.rstrip(), file=sys.stderr, flush=True)
            if proc.returncode != 0:
                raise RuntimeError(f"bench exit {proc.returncode}: {proc.stderr.strip()[:4000]}")
            result = json.loads(proc.stdout)
            validate_bench(result, item, payload["clevel"], payload["modes"], phase)
            status = "CLEAN" if end["load1"] <= LOAD_LIMIT else "LOADED"
        except (OSError, subprocess.SubprocessError, ValueError, RuntimeError, KeyError, TypeError) as ex:
            end = boundary()
            status, error = "ERROR", f"{type(ex).__name__}: {ex}"
    record = {**payload, "status": status, "start": start, "end": end, "bench": result, "error": error}
    append_json(work / "raw.jsonl", record)
    print(f"{phase} group={payload['group']} {payload['input_id']} L{payload['clevel']} "
          f"{payload['modes'][0]} attempt={payload['attempt']} {status} load={start['load1']}/{end['load1']}", flush=True)
    return 1 if status == "ERROR" else 0


def read_raw(work):
    path = work / "raw.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def key(record):
    return (record["phase"], record["group"], record["input_id"], record["clevel"], tuple(record["modes"]))


def plan(phase, inputs, group=0):
    if phase == "aa":
        return [{"phase": phase, "group": group, "input_id": anchor, "clevel": level, "modes": [mode, mode]}
                for anchor in ANCHORS for level in LEVELS for mode in MODES[level]]
    if phase == "negative":
        return [{"phase": phase, "group": 0, "input_id": ANCHORS[0], "clevel": 5, "modes": NEGATIVE_MODES}]
    cells = [(name, level) for name in inputs for level in LEVELS]
    return [{"phase": phase, "group": 0, "input_id": name, "clevel": level,
             "modes": MODES[level][i % len(MODES[level]):] + MODES[level][:i % len(MODES[level])]}
            for i, (name, level) in enumerate(cells)]


def clean_rows(records, cells):
    rows = []
    for cell in cells:
        matching = [r for r in records if key(r) == key(cell) and r["status"] == "CLEAN"]
        require(len(matching) <= 1, "multiple CLEAN records for the same cell")
        if matching:
            rows.append(matching[0])
    return rows


def run_cell(work, cell):
    while True:
        records = read_raw(work)
        matching = [r for r in records if key(r) == key(cell)]
        clean = [r for r in matching if r["status"] == "CLEAN"]
        require(len(clean) <= 1, "duplicate CLEAN cell")
        if clean:
            return
        require(not any(r["status"] == "ERROR" for r in matching), "cell has an ERROR receipt; diagnose before restart")
        attempts = [r for r in matching if r["status"] == "LOADED"]
        require(len(attempts) < MAX_LOADED_ATTEMPTS, f"cell exhausted {MAX_LOADED_ATTEMPTS} timing attempts")
        payload = {**cell, "attempt": len(attempts) + 1}
        command = ["bash", str(LOCK), "--timeout", "7200", "--who",
                   f"HW-BLIZZ-2 {cell['phase']} {cell['input_id']} L{cell['clevel']}", "--",
                   sys.executable, str(Path(__file__).resolve()), str(work), "_cell", json.dumps(payload)]
        with (work / "lock.stderr").open("a", encoding="utf-8", newline="\n") as log:
            proc = subprocess.run(command, stderr=log, check=False)
            log.flush()
            os.fsync(log.fileno())
        new = read_raw(work)
        require(len(new) == len(records) + 1 and key(new[-1]) == key(cell),
                f"locked cell did not produce exactly one receipt (exit {proc.returncode})")
        latest = new[-1]
        if proc.returncode != 0 or latest["status"] == "ERROR":
            raise RuntimeError(f"cell failed: {latest['error'] or proc.returncode}")
        if latest["status"] == "CLEAN":
            return
        require(latest["status"] in ("WAIT", "LOADED"), "unexpected receipt status")
        if latest["status"] == "WAIT":
            time.sleep(30)


def speeds(record, lane):
    n = record["bench"]["input_bytes"]
    return tuple(median(n * sample[direction + 1] * 1000 / sample[direction]
                        for sample in lane["rounds"]) for direction in (0, 2))


def spread(a, b):
    return 200 * abs(a - b) / (a + b)


def aa_result(work, inputs, group):
    cells = plan("aa", inputs, group)
    rows = clean_rows(read_raw(work), cells)
    require(len(rows) == len(cells), f"A/A group {group} incomplete ({len(rows)}/{len(cells)})")
    results = []
    for row in rows:
        a, b = row["bench"]["lanes"]
        require(a["stored_bytes"] == b["stored_bytes"] and a["actual_block"] == b["actual_block"],
                "A/A duplicate archive geometry differs")
        diffs = [spread(x, y) for x, y in zip(speeds(row, a), speeds(row, b))]
        results.append({"input_id": row["input_id"], "clevel": row["clevel"], "mode": a["mode"], "C_pct": diffs[0], "D_pct": diffs[1]})
    worst = max(max(row["C_pct"], row["D_pct"]) for row in results)
    report = {"phase": "aa", "group": group, "max_spread_pct": worst, "pass": worst <= AA_LIMIT_PCT, "rows": results}
    print(json.dumps(report, sort_keys=True), flush=True)
    require(report["pass"], f"A/A group {group} FAIL ({worst:.6f}% > {AA_LIMIT_PCT}%)")


def current_aa(work, inputs):
    groups = {r["group"] for r in read_raw(work) if r["phase"] == "aa"}
    require(groups, "no A/A group available")
    aa_result(work, inputs, max(groups))


def negative_result(work, inputs):
    cells = plan("negative", inputs)
    rows = clean_rows(read_raw(work), cells)
    require(len(rows) == 1, "negative control incomplete")
    row = rows[0]
    tiny, fixed = row["bench"]["lanes"]
    ratio = speeds(row, tiny)[1] / speeds(row, fixed)[1]
    passed = tiny["actual_block"] == 1024 and fixed["actual_block"] == 262144 and ratio <= 0.9
    print(json.dumps({"phase": "negative", "tiny_actual_block": tiny["actual_block"],
                      "fixed_actual_block": fixed["actual_block"], "D_tiny_over_fixed": ratio, "pass": passed}), flush=True)
    require(passed, "negative control FAIL")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("phase", choices=["aa", "negative", "grid", "_cell"])
    parser.add_argument("payload", nargs="?")
    parser.add_argument("--group", type=int)
    args = parser.parse_args()
    work = args.work.resolve(strict=True)
    if args.phase == "_cell":
        require(args.payload is not None and args.group is None, "internal cell arguments")
        return run_inner(work, json.loads(args.payload))
    require(args.payload is None, "unexpected payload")
    require((args.group is not None) == (args.phase == "aa"), "A/A requires explicit --group N")
    require(args.group is None or args.group > 0, "A/A group must be positive")
    with (work / "runner.lock").open("a+") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        inputs = read_inputs(work)
        check_identity(work, inputs)
        if args.phase != "aa":
            current_aa(work, inputs)
        if args.phase == "grid":
            negative_result(work, inputs)
        cells = plan(args.phase, inputs, args.group or 0)
        for cell in cells:
            run_cell(work, cell)
        check_identity(work, inputs)
        if args.phase == "aa":
            aa_result(work, inputs, args.group)
        elif args.phase == "negative":
            negative_result(work, inputs)
        else:
            require(len(clean_rows(read_raw(work), cells)) == len(cells), "incomplete grid")
            print(f"GRID PASS: {len(cells)} CLEAN cells", flush=True)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"STOP: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
        sys.exit(1)
