#!/usr/bin/env python3
"""Locked, resumable raw DEFLATE experiment; every attempt gets a receipt."""
import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


CPU = 2
LOCK = Path.home() / "yasha-context/tools/bench-lock"
CODECS = {("libdeflate", 12), ("zlib-turbo", 11), ("zlib-turbo", 12)}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def read_json(path):
    return json.loads(path.read_text())


def read_rows(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines()]


def append(path, row):
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, sort_keys=True, allow_nan=False, separators=(",", ":")) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def fixture(work, file_id):
    rows = read_json(work / "inputs.json")["inputs"]
    matches = [r for r in rows if r["id"] == file_id]
    require(len(matches) == 1, "unknown input")
    return matches[0], Path(read_json(work / "paths.json")[file_id])


def verify_input(row, path):
    require(path.stat().st_size == row["bytes"] and digest(path) == row["sha256"], "input changed: " + row["id"])


def proc_snapshot():
    result = {}
    for path in Path("/proc").iterdir():
        if not path.name.isdecimal():
            continue
        try:
            value = (path / "stat").read_text()
            end = value.rfind(")")
            fields = value[end + 2:].split()
            result[int(path.name)] = (int(fields[1]), int(fields[11]) + int(fields[12]), int(fields[19]), value[value.find("(") + 1:end])
        except (OSError, ValueError, IndexError):
            continue
    return result


def foreign_load():
    start = proc_snapshot()
    own = {os.getpid()}
    pid = os.getpid()
    while pid in start and start[pid][0] not in own:
        pid = start[pid][0]
        own.add(pid)
    t0 = time.monotonic()
    time.sleep(0.35)
    end = proc_snapshot()
    elapsed = time.monotonic() - t0
    hz = os.sysconf("SC_CLK_TCK")
    active = []
    for pid, row in end.items():
        if pid in own or pid not in start or row[2] != start[pid][2]:
            continue
        pct = 100 * (row[1] - start[pid][1]) / (hz * elapsed)
        if pct > 0:
            active.append({"pid": pid, "comm": row[3], "cpu_pct": pct})
    return sorted(active, key=lambda x: -x["cpu_pct"])[:8]


def boundary(work, file_id, cycle, attempt, label):
    foreign = foreign_load()
    load = Path("/proc/loadavg").read_text().split()
    freq = Path(f"/sys/devices/system/cpu/cpu{CPU}/cpufreq/scaling_cur_freq")
    sample = {"utc": datetime.now(timezone.utc).isoformat(), "load1": float(load[0]), "load5": float(load[1]), "load15": float(load[2]),
              "nproc": int(subprocess.check_output(["nproc"], text=True)), "host_cpus": os.cpu_count(), "affinity": sorted(os.sched_getaffinity(0)),
              "foreign_max_pct": foreign[0]["cpu_pct"] if foreign else 0.0,
              "cpu_frequency_khz": int(freq.read_text()) if freq.exists() else None}
    append(work / "admission-private.jsonl", {"file_id": file_id, "cycle": cycle, "attempt": attempt, "boundary": label, "sample": sample, "top": foreign})
    return sample


def validate_rows(rows, n, size):
    require(len(rows) == n, "harness returned wrong row count")
    for r in rows:
        require((r["codec"], r["level"]) in CODECS and r["input_bytes"] == size, "harness codec/input mismatch")
        require(r["cross_libdeflate_ok"] and r["output_guard_ok"] and r["archive_bytes"] > 0 and len(r["archive_sha256"]) == 64, "harness failed byte or guard check")


def worker(work, file_id, cycle, attempt):
    row, path = fixture(work, file_id)
    require(os.sched_getaffinity(0) == {CPU}, "wrong affinity")
    start = boundary(work, file_id, cycle, attempt, "start")
    out = {"file_id": file_id, "cycle": cycle, "attempt": attempt, "status": None,
           "start": start, "end": None, "rows": [], "error": None,
           "inputs_sha256": digest(work / "inputs.json"), "binary_sha256": digest(work / "bin/current")}
    predicted_long = row["bytes"] >= 128 * (1 << 20)
    if start["load1"] > 1 or (predicted_long and (start["load1"] >= 0.3 or start["foreign_max_pct"] > 10)):
        out.update(status="WAIT", end=start, reason="initial load gate")
        return out
    began = time.monotonic()
    try:
        verify_input(row, path)
        proc = subprocess.run([str(work / "bin/current"), "--cycle", str(cycle), str(path)], capture_output=True, text=True, timeout=1740)
        out["rows"] = [json.loads(line) for line in proc.stdout.splitlines()]
        require(proc.returncode == 0, f"harness exited {proc.returncode}: {proc.stderr.strip()}")
        validate_rows(out["rows"], 6, row["bytes"])
        require(all(r["cross_zlib_ok"] and r["decode_byte_equal"] for r in out["rows"]), "cross-decode failed")
        verify_input(row, path)
        end = boundary(work, file_id, cycle, attempt, "end")
        require(end["affinity"] == [CPU], "affinity changed")
        elapsed = time.monotonic() - began
        long_cycle = elapsed > 300
        clean = (start["load1"] < 0.3 and start["foreign_max_pct"] <= 10 and end["foreign_max_pct"] <= 10) if long_cycle else (start["load1"] <= 1 and end["load1"] <= 1)
        out.update(end=end, elapsed_s=elapsed, long=long_cycle, status="CLEAN" if clean else "LOADED")
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        out.update(status="ERROR", error=str(exc), end=boundary(work, file_id, cycle, attempt, "error"))
    return out


def lock_command(work, who, command):
    proc = subprocess.run(["bash", str(LOCK), "--timeout", "900", "--who", who, "--", *command], capture_output=True, text=True)
    with (work / "lock.stderr").open("a", encoding="utf-8") as handle:
        handle.write(proc.stderr)
    return proc


def check_worker(work, key, historical_mode):
    row, src = fixture(work, key)
    require(os.sched_getaffinity(0) == {CPU}, "wrong check affinity")
    verify_input(row, src)
    binary = work / "bin" / ("historical" if historical_mode else "current")
    command = [str(binary), "--check", str(src), "--wrapped"]
    if historical_mode:
        command.append("--libdeflate-only")
    proc = subprocess.run(command, capture_output=True, text=True, timeout=1740)
    result = [json.loads(line) for line in proc.stdout.splitlines()]
    require(proc.returncode == 0, f"check {key} error: {proc.stderr}")
    validate_rows(result, 3, row["bytes"])
    require(all(r["cross_zlib_ok"] is (None if historical_mode else True) and (r["wrapped_payload_equal"] is True if r["codec"] == "zlib-turbo" else r["wrapped_payload_equal"] is None) for r in result), "raw/wrapped or decoder control failed")
    verify_input(row, src)
    return {"file_id": key, "status": "PASS", "rows": result, "inputs_sha256": digest(work / "inputs.json"), "binary_sha256": digest(binary)}


def historical(work):
    path = work / "historical.jsonl"
    rows = read_json(work / "inputs.json")["inputs"]
    done = {r["file_id"] for r in read_rows(path) if r["status"] == "PASS"}
    for row in rows:
        key = row["id"]
        if "historical_expected" not in row or key in done:
            continue
        while True:
            proc = lock_command(work, "HW-LIBDEFLATE-483 historical " + key, ["taskset", "-c", str(CPU), sys.executable, str(Path(__file__).resolve()), str(work), "check-worker", "--file", key, "--historical"])
            if proc.returncode != 3:
                break
            print(f"historical {key}: lock WAIT", flush=True)
        require(proc.returncode == 0, f"historical {key} error: {proc.stderr}")
        append(path, json.loads(proc.stdout))
        print(f"historical {key}: PASS (byte-exact decode + matching raw/wrapped payload)", flush=True)


def control(work):
    path = work / "control.jsonl"
    if path.exists():
        require(len(read_rows(path)) == 1 and read_rows(path)[0]["status"] == "PASS", "bad current control receipt")
        return
    while True:
        proc = lock_command(work, "HW-LIBDEFLATE-483 current raw control", ["taskset", "-c", str(CPU), sys.executable, str(Path(__file__).resolve()), str(work), "check-worker", "--file", "silesia/xml"])
        if proc.returncode != 3:
            break
    require(proc.returncode == 0, f"current control error: {proc.stderr}")
    append(path, json.loads(proc.stdout))
    print("current raw/wrapped + both decoders control: PASS", flush=True)


def run(work, selected_file=None):
    path = work / "raw.jsonl"
    rows = read_json(work / "inputs.json")["inputs"]
    require(not selected_file or selected_file in {r["id"] for r in rows}, "unknown selected input")
    require(len(read_rows(work / "historical.jsonl")) == 13, "historical control incomplete")
    require((work / "control.jsonl").exists(), "current raw/wrapped control missing")
    # Historical work is complete; prioritize the new data types before current reference reruns.
    for row in sorted(rows, key=lambda x: "historical_expected" in x):
        key = row["id"]
        if selected_file and key != selected_file:
            continue
        blocked = False
        for cycle in range(1, 6):
            previous = [r for r in read_rows(path) if r["file_id"] == key and r["cycle"] == cycle]
            if any(r["status"] == "CLEAN" for r in previous):
                continue
            require(not any(r["status"] == "ERROR" for r in previous), f"correctness ERROR on {key}/{cycle}; manual diagnosis required")
            attempts = sum(r["status"] == "LOADED" for r in previous)
            number = max((r["attempt"] for r in previous), default=0)
            while attempts < 3:
                number += 1
                proc = lock_command(work, f"HW-LIBDEFLATE-483 {key} cycle {cycle} attempt {number}",
                    ["taskset", "-c", str(CPU), sys.executable, str(Path(__file__).resolve()), str(work), "worker", "--file", key, "--cycle", str(cycle), "--attempt", str(number)])
                if proc.returncode == 3:
                    result = {"file_id": key, "cycle": cycle, "attempt": number, "status": "WAIT", "reason": "bench-lock wait timeout", "start": None, "end": None, "rows": []}
                else:
                    require(proc.returncode == 0, f"worker process error {proc.returncode}: {proc.stderr}")
                    result = json.loads(proc.stdout)
                append(path, result)
                print(f"{key} cycle {cycle} attempt {number}: {result['status']}", flush=True)
                if result["status"] == "ERROR":
                    raise ValueError(result["error"])
                if result["status"] == "CLEAN":
                    break
                if result["status"] == "WAIT":
                    time.sleep(60)
                    continue
                require(result["status"] == "LOADED", "unknown receipt status")
                attempts += 1
            else:
                blocked = True
                break
        if blocked:
            print(f"{key}: BLOCKED after three LOADED attempts on same cycle; no partial speed release", flush=True)
        else:
            print(f"{key}: complete five CLEAN cycles", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("phase", choices=("historical", "control", "run", "worker", "check-worker"))
    parser.add_argument("--file")
    parser.add_argument("--cycle", type=int)
    parser.add_argument("--attempt", type=int)
    parser.add_argument("--historical", action="store_true")
    args = parser.parse_args()
    work = args.work.resolve(strict=True)
    if args.phase == "worker":
        require(args.file is not None and 1 <= args.cycle <= 5 and args.attempt >= 1, "invalid worker arguments")
        print(json.dumps(worker(work, args.file, args.cycle, args.attempt), allow_nan=False))
        return
    if args.phase == "check-worker":
        print(json.dumps(check_worker(work, args.file, args.historical)))
        return
    with (work / "runner.lock").open("a") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.phase == "historical":
            historical(work)
        elif args.phase == "control":
            control(work)
        else:
            run(work, args.file)


if __name__ == "__main__":
    main()
