#!/usr/bin/env python3
"""Prepare fixed Blosc chunks, then compare three reader arrangements under OVH-BENCH."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time


CODECS = ("blizz1", "blizz2", "blosclz5", "lz45")
BLOCKS = (128 * 1024, 256 * 1024)
MODES = ("1", "8", "8x1")
ROUNDS = 5
MAX_ATTEMPTS = 2
START_LOAD = 0.3
FOREIGN_MAX = 10.0
LOCK = Path.home() / "yasha-context/tools/bench-lock"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path, obj):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def append_json(path, obj):
    with path.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(obj, allow_nan=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def inputs(work):
    rows = read_json(work / "inputs.json")["inputs"]
    require(len(rows) == 5 and len({row["id"] for row in rows}) == 5,
            "expected five original inputs")
    for row in rows:
        require(re.fullmatch(r"[\w-]+", row["id"]) and row["typesize"] == 2,
                "unknown input identity")
        require(Path(row["file"]).name == row["file"] and
                re.fullmatch(r"[0-9a-f]{64}", row["sha256"]), "invalid input manifest")
        require(isinstance(row["bytes"], int) and row["bytes"] > 0, "invalid input size")
    return rows


def cells(work):
    for row in inputs(work):
        for codec in CODECS:
            for block in BLOCKS:
                yield row, codec, block


def cell_name(row, codec, block):
    return f"{row['id']}--{codec}--{block}"


def environment():
    env = {k: v for k, v in os.environ.items() if not k.startswith("BLOSC")}
    env["LC_ALL"] = "C"
    return env


def topology(cpus):
    require(len(cpus) == len(set(cpus)) == 8 and
            set(cpus).issubset(os.sched_getaffinity(0)), "need eight available physical cores")
    result = []
    for cpu in cpus:
        path = Path(f"/sys/devices/system/cpu/cpu{cpu}/topology")
        result.append({"cpu": cpu,
                       "package": int((path / "physical_package_id").read_text()),
                       "core": int((path / "core_id").read_text()),
                       "thread_siblings": (path / "thread_siblings_list").read_text().strip()})
    require(len({(v["package"], v["core"]) for v in result}) == 8, "SMT siblings in CPU set")
    return result


def validate_identity(work, cpus):
    passport_path = work / "passport.json"
    passport = read_json(passport_path)
    binary = work / "bench"
    linked = subprocess.check_output(["ldd", str(binary)], env=environment(), text=True)
    match = re.search(r"^\s*libblosc2\.so\S*\s*=>\s*(\S+)", linked, re.MULTILINE)
    require(match is not None, "cannot identify libblosc2 from ldd")
    binary_hashes = {"bench": sha256(binary), "libblosc2": sha256(Path(match.group(1)))}
    require(binary_hashes == passport["binary_sha256"], "binary SHA differs from passport")
    for name in ("run.py", "reduce.py", "bench.c", "inputs.json"):
        require(sha256(work / name) == passport["source_sha256"][name], f"{name} changed")
    require(sha256(work / "inputs.json") == passport["inputs_sha256"], "input manifest changed")
    for row in inputs(work):
        path = work / "inputs" / row["file"]
        require(path.stat().st_size == row["bytes"] and sha256(path) == row["sha256"],
                f"input bytes changed: {row['id']}")
    identity = {"passport_sha256": sha256(passport_path), "binary_sha256": binary_hashes,
                "inputs_sha256": passport["inputs_sha256"], "topology": topology(cpus)}
    path = work / "runner-identity.json"
    if path.exists():
        require(read_json(path) == identity, "resume would change benchmark identity")
    else:
        save_json(path, identity)


def bench(work, arguments):
    cmd = [str(work / "bench"), *map(str, arguments)]
    result = subprocess.run(cmd, text=True, capture_output=True, env=environment(), timeout=120)
    if result.stderr:
        print(result.stderr, file=sys.stderr, end="", flush=True)
    if result.returncode:
        raise RuntimeError(f"bench exit {result.returncode}: {result.stderr[:1000]}")
    return json.loads(result.stdout)


def validate_archive(meta, row, codec, block):
    require(meta["input_bytes"] == row["bytes"] and meta["typesize"] == 2 and
            meta["codec"] == codec and meta["requested_block"] == block and
            meta["actual_block"] == block, "archive metadata mismatch")
    require(meta["byte_equal"] is True and meta["deterministic"] is True and
            meta["truncation_rejected"] is True, "archive correctness control failed")
    require(isinstance(meta["stored_bytes"], int) and meta["stored_bytes"] > 0,
            "invalid archive size")


def prepare(work, cpus):
    directory = work / "archives"
    directory.mkdir(exist_ok=True)
    path = work / "archive-manifest.json"
    manifest = read_json(path) if path.exists() else {}
    expected = set()
    # Archive creation and controls take place outside the timing interval.
    # Restrict compression to the same physical core as the one-reader lane.
    previous = os.sched_getaffinity(0)
    os.sched_setaffinity(0, {cpus[0]})
    try:
        for row, codec, block in cells(work):
            name = cell_name(row, codec, block)
            expected.add(name)
            archive = directory / (name + ".blosc")
            if name in manifest:
                meta = manifest[name]
                validate_archive(meta, row, codec, block)
                require(archive.stat().st_size == meta["stored_bytes"] and
                        sha256(archive) == meta["archive_sha256"], f"archive changed: {name}")
                continue
            require(not archive.exists(), f"orphan archive {name}, inspect before resuming")
            meta = bench(work, ["make", work / "inputs" / row["file"], 2, codec, block, archive])
            validate_archive(meta, row, codec, block)
            require(archive.stat().st_size == meta["stored_bytes"], "archive size mismatch")
            manifest[name] = {**meta, "archive_sha256": sha256(archive)}
            save_json(path, manifest)
    finally:
        os.sched_setaffinity(0, previous)
    require(set(manifest) == expected, "wrong archive inventory")
    return manifest


def process_snapshot():
    processes = {}
    timestamp = time.monotonic_ns()
    for path in Path("/proc").iterdir():
        if not path.name.isdigit():
            continue
        try:
            data = (path / "stat").read_text(errors="replace")
            end = data.rindex(")")
            fields = data[end + 2:].split()
            pid = int(path.name)
            processes[pid] = {"pid": pid, "comm": data[data.index("(")+1:end],
                              "ppid": int(fields[1]), "cpu_ticks": int(fields[11]) + int(fields[12]),
                              "start_ticks": int(fields[19])}
        except (OSError, ValueError, IndexError):
            continue
    return timestamp, processes


def foreign_delta(first, last):
    elapsed = (last[0] - first[0]) / 1e9
    require(elapsed > 0, "invalid /proc snapshot times")
    # Exclude only the current runner, its ancestry, and descendants of this runner.
    # An unrelated session with the same uid or the same executable remains foreign.
    processes = {**first[1], **last[1]}
    ours = {os.getpid()}
    ancestors = set()
    pid = os.getpid()
    while pid in processes and pid not in ancestors:
        ancestors.add(pid)
        pid = processes[pid]["ppid"]
    for pid in processes:
        parent = pid
        visited = set()
        while parent in processes and parent not in visited:
            if parent == os.getpid():
                ours.add(pid)
                break
            visited.add(parent)
            parent = processes[parent]["ppid"]
    values = []
    hz = os.sysconf("SC_CLK_TCK")
    for pid, row in last[1].items():
        if pid in ours or pid in ancestors:
            continue
        before = first[1].get(pid)
        old_ticks = before["cpu_ticks"] if before and before["start_ticks"] == row["start_ticks"] else 0
        delta = max(0, row["cpu_ticks"] - old_ticks)
        if delta:
            values.append({**row, "delta_ticks": delta, "cpu_pct": delta / hz / elapsed * 100})
    values.sort(key=lambda x: x["cpu_pct"], reverse=True)
    return {"elapsed_s": elapsed, "foreign_by_cpu": values,
            "max_foreign_pct": values[0]["cpu_pct"] if values else 0.0}


def boundary(cpus):
    freqs = {}
    for cpu in cpus:
        path = Path(f"/sys/devices/system/cpu/cpu{cpu}/cpufreq/scaling_cur_freq")
        try:
            freqs[str(cpu)] = int(path.read_text())
        except (OSError, ValueError):
            freqs[str(cpu)] = None
    load = Path("/proc/loadavg").read_text().strip()
    return {"utc": datetime.now(timezone.utc).isoformat(), "loadavg": load,
            "load1": float(load.split()[0]), "nproc": len(os.sched_getaffinity(0)), "freq_khz": freqs}


def admit(cpus):
    first = process_snapshot()
    time.sleep(0.35)
    delta = foreign_delta(first, process_snapshot())
    return {**boundary(cpus), **delta}


def sequence():
    # Alternate forward/reverse order per cycle, and mirror each A arm by its B arm.
    for repeat in range(ROUNDS):
        order = MODES if repeat % 2 == 0 else MODES[::-1]
        arms = ("A", "B") if repeat % 2 == 0 else ("B", "A")
        for arm, modes in ((arms[0], order), (arms[1], order[::-1])):
            for mode in modes:
                yield str(repeat), arm, mode


def validate_sample(sample, row, codec, block, mode, repeat, arm):
    require(sample["input_bytes"] == row["bytes"] and sample["typesize"] == 2 and
            sample["codec"] == codec and sample["requested_block"] == block and
            sample["actual_block"] == block and sample["mode"] == mode and
            sample["repeat"] == repeat and sample["arm"] == arm, "sample identity mismatch")
    require(sample["byte_equal"] is True, "sample reconstruction failed")
    require(sample["readers"] == (8 if mode == "8x1" else 1) and
            sample["nthreads"] == (8 if mode == "8" else 1), "sample thread count mismatch")
    require(sample["elapsed_ns"] >= 1_000_000_000 and sample["count"] > 0 and
            sample["end_ns"] - sample["start_ns"] == sample["elapsed_ns"], "wrong timing interval")
    require(len(sample["reader_metrics"]) == sample["readers"] and
            all(m["warm_ns"] >= 250_000_000 and m["count"] > 0
                for m in sample["reader_metrics"]) and
            sum(m["count"] for m in sample["reader_metrics"]) == sample["count"], "bad per-reader accounting")
    latency = sample["latency_samples_ns"]
    require(mode == "8" or len(latency) == 1000, "missing latency samples")
    require(all(type(s) is int and s > 0 for s in latency), "invalid latency sample")


def attempt_paths(work, name):
    directory = work / "attempts"
    return sorted(directory.glob(name + ".a*.jsonl"))


def attempt_status(path):
    rows = read_jsonl(path)
    require(rows and rows[0]["kind"] == "begin" and rows[-1]["kind"] == "end",
            f"incomplete attempt {path.name}, inspect before resuming")
    return rows[-1]["status"]


def check_cell(work, row, codec, block, cpus, archive_meta):
    name = cell_name(row, codec, block)
    previous = attempt_paths(work, name)
    statuses = [attempt_status(p) for p in previous]
    if "CLEAN" in statuses:
        require(statuses.count("CLEAN") == 1, "duplicate clean archive group")
        return "DONE"
    require("ERROR" not in statuses and set(statuses) <= {"LOADED"}, "previous blocking error")
    require(len(statuses) < MAX_ATTEMPTS, f"{name}: load attempts exhausted")
    start = admit(cpus)
    if start["max_foreign_pct"] > FOREIGN_MAX:
        append_json(work / "admission.jsonl", {"name": name, "status": "WAIT_FOREIGN", **start})
        return "WAIT"
    # Load1 is admitted at the input-batch boundary; it is expected to rise with
    # eight workers. Recheck actual foreign CPU at each cell boundary.
    path = work / "attempts" / f"{name}.a{len(statuses)+1}.jsonl"
    archive = work / "archives" / (name + ".blosc")
    require(sha256(archive) == archive_meta["archive_sha256"], f"{name}: archive changed")
    append_json(path, {"kind": "begin", "name": name, "attempt": len(statuses)+1, "input_id": row["id"],
                       "codec": codec, "block": block, "archive_sha256": archive_meta["archive_sha256"],
                       "start": start})
    first = process_snapshot()
    status, error = "ERROR", None
    try:
        for repeat, arm, mode in sequence():
            sample = bench(work, ["read", work / "inputs" / row["file"], 2, codec, block, mode,
                                  ",".join(map(str, cpus)), repeat, arm, archive])
            validate_sample(sample, row, codec, block, mode, repeat, arm)
            require(sample["stored_bytes"] == archive_meta["stored_bytes"], "archive size changed")
            append_json(path, {"kind": "sample", "sample": sample})
        status = "CLEAN"
    except Exception as ex:
        error = f"{type(ex).__name__}: {ex}"
    delta = foreign_delta(first, process_snapshot())
    end = {**boundary(cpus), **delta}
    if status == "CLEAN" and end["max_foreign_pct"] > FOREIGN_MAX:
        status = "LOADED"
    append_json(path, {"kind": "end", "status": status, "end": end, "error": error})
    print(f"{name} attempt={len(statuses)+1} {status} foreign={end['max_foreign_pct']:.2f}%", flush=True)
    if status == "ERROR":
        raise RuntimeError(error)
    if status == "LOADED" and len(statuses)+1 >= MAX_ATTEMPTS:
        raise RuntimeError(f"{name}: load attempts exhausted")
    return status


def batch(work, input_id, cpus):
    start = admit(cpus)
    allowed = start["load1"] < START_LOAD and start["max_foreign_pct"] <= FOREIGN_MAX
    append_json(work / "admission.jsonl", {"batch": input_id, "status": "ADMIT" if allowed else "WAIT", **start})
    if not allowed:
        return 0
    manifest = read_json(work / "archive-manifest.json")
    for row, codec, block in cells(work):
        if row["id"] == input_id:
            result = check_cell(work, row, codec, block, cpus, manifest[cell_name(row, codec, block)])
            if result in ("WAIT", "LOADED"):
                break
    append_json(work / "admission.jsonl", {"batch": input_id, "status": "RELEASE", **boundary(cpus)})
    return 0


def outer(work, cpus):
    validate_identity(work, cpus)
    prepare(work, cpus)
    (work / "attempts").mkdir(exist_ok=True)
    for row in inputs(work):
        names = [cell_name(row, codec, block) for codec in CODECS for block in BLOCKS]
        while not all(any(attempt_status(p) == "CLEAN" for p in attempt_paths(work, name)) for name in names):
            command = ["bash", str(LOCK), "--timeout", "7200", "--who", "HW-BLIZZ-3 " + row["id"], "--",
                       sys.executable, str(Path(__file__).resolve()), str(work), "--cpus",
                       ",".join(map(str, cpus)), "--batch", row["id"]]
            with (work / "lock.stderr").open("a", encoding="utf-8") as log:
                result = subprocess.run(command, stderr=log)
            require(result.returncode == 0, f"locked batch failed: exit {result.returncode}")
            if not all(any(attempt_status(p) == "CLEAN" for p in attempt_paths(work, name)) for name in names):
                time.sleep(30)
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--cpus", required=True, help="eight comma-separated physical CPU representatives")
    parser.add_argument("--batch")
    args = parser.parse_args()
    cpu_list = [int(cpu) for cpu in args.cpus.split(",")]
    directory = args.work.resolve(strict=True)
    raise SystemExit(batch(directory, args.batch, cpu_list) if args.batch else outer(directory, cpu_list))
