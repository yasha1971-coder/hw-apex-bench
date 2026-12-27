#!/usr/bin/env python3
"""Locked, resumable ABBA comparison of the exact HW-RAPIDGZ-1 BGZF fixture."""
import argparse
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path
import random
import signal
from statistics import median
import os
import subprocess
import sys
import time

CPU = 2
READ = 4096
CHUNK = 16384
CYCLES = 5
WARM_NS = 250_000_000
LOAD_LIMIT = 1.0
AA_LIMIT = Fraction(3, 100)
MAX_LOADED = 3
MAX_CLEAN = 2
LOCK = Path.home() / "yasha-context/tools/bench-lock"
PAIRS = ("pread-1", "pread-default", "bytesio-1", "bytesio-default", "native-pread-1")
KNOWN = {
    "raw_path": (253935557, "04ee6db2e94ccc4daddc168453189d8c17a01454ba67ac0443a73a0401408ee0"),
    "archive_path": (82264992, "046e714000dbce0611bbefbd1fbe70ab0b95c10e537abc0365328d2ab51ace5f"),
    "gzi_path": (247976, "eb1fe3d4904a51320583be4b247cbfcb6da20b6196b4cb8b70ed4326d99d1ac6"),
    "derived_gzi_path": (247992, "f8bcef681e0669080620e11ba8d6f5d0359878e475c37fa5891d0e36badaf17e"),
    "region_time_path": (4128520, "4157fed3edf4ebfad8e10a76b0055d53ec5e53abc5bc0e54437b9301dccd8b02"),
    "offsets_path": (9520, "df204b4863f3373bc84b6522fa6fb5652d58036630ee33535e42f8e176e26cc2"),
}
EXTENSION_SHA = "ba30f98020d63de5eb29b2c77baf0d93ad0e23f5decdecd455b84a05390fc419"
FILE_KEYS = (*KNOWN, "native_index_path")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def append_json(path, value):
    with path.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False, separators=(",", ":")) + "\n")
        f.flush()
        os.fsync(f.fileno())


def read_raw(work):
    path = work / "raw.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def manifest(work):
    data = json.loads((work / "manifest.json").read_text(encoding="utf-8"))
    paths = {key: Path(data[key]) for key in FILE_KEYS}
    require(all(p.is_absolute() for p in paths.values()), "fixture paths must be absolute")
    for key in FILE_KEYS:
        item = data["files"][key]
        require(type(item["bytes"]) is int and item["bytes"] > 0 and
                len(item["sha256"]) == 64 and all(c in "0123456789abcdef" for c in item["sha256"]),
                f"invalid file passport: {key}")
        if key in KNOWN:
            require((item["bytes"], item["sha256"]) == KNOWN[key], f"frozen fixture differs: {key}")
        require(paths[key].is_file() and paths[key].stat().st_size == item["bytes"], f"wrong file size: {key}")
    require(data.get("rapidgzip_extension_sha256", EXTENSION_SHA) == EXTENSION_SHA,
            "rapidgzip extension pin differs")
    return data, paths


def verify_files(data, paths):
    for key, path in paths.items():
        item = data["files"][key]
        require(path.stat().st_size == item["bytes"] and sha256(path) == item["sha256"],
                f"fixture SHA or size differs: {key}")


def identity(work):
    return {"manifest_sha256": sha256(work / "manifest.json"), "bench_sha256": sha256(Path(__file__))}


def read_offsets(path, raw_bytes):
    offsets = [int(x) for x in path.read_text(encoding="ascii").splitlines()]
    rng = random.Random(0xCABE2026)
    limit = raw_bytes - READ
    expected = [0, 4094, CHUNK - 2, 65534, limit]
    expected += [rng.randrange(limit + 1) for _ in range(1000 - len(expected))]
    require(offsets == expected, "frozen offsets differ")
    return offsets


def verify_rapidgzip(module):
    require(module.__version__ == "0.16.2", "rapidgzip version differs")
    candidates = set()
    for name, imported in tuple(sys.modules.items()):
        if "rapidgzip" in name.lower():
            path = getattr(imported, "__file__", None)
            if path and Path(path).suffix == ".so":
                candidates.add(Path(path))
    require(any(sha256(path) == EXTENSION_SHA for path in candidates), "rapidgzip extension SHA differs")


def sys_value(path):
    try:
        return Path(path).read_text(encoding="ascii").strip()
    except OSError:
        return None


def boundary():
    load1, load5, load15 = (float(x) for x in Path("/proc/loadavg").read_text().split()[:3])
    return {
        "utc": datetime.now(timezone.utc).isoformat(), "load1": load1, "load5": load5, "load15": load15,
        "nproc": int(subprocess.check_output(["nproc"], text=True).strip()), "host_logical_cpus": os.cpu_count(),
        "affinity": sorted(os.sched_getaffinity(0)),
        "cpu2_governor": sys_value("/sys/devices/system/cpu/cpu2/cpufreq/scaling_governor"),
        "cpu2_cur_freq_khz": sys_value("/sys/devices/system/cpu/cpu2/cpufreq/scaling_cur_freq"),
    }


def ht_round(paths, offsets):
    command = [str(paths["region_time_path"]), str(paths["raw_path"]), "bgzf",
               str(paths["archive_path"]), str(paths["gzi_path"]), str(CHUNK), str(READ),
               str(paths["offsets_path"]), "time", "1"]
    run = subprocess.run(command, capture_output=True, text=True, timeout=180, check=True)
    if run.stderr:
        print(run.stderr, file=sys.stderr, end="", flush=True)
    times = [int(value) for value in run.stdout.split()]
    require(len(times) == len(offsets) and min(times) > 0, "invalid HTSlib native samples")
    return {"request_ns": times, "index_import_ns": None, "warm_queries": None, "warm_elapsed_ns": None}


def trace(reader, original, offsets, timed):
    times = []
    for offset in offsets:
        if timed:
            start = time.perf_counter_ns()
        reader.seek(offset)
        restored = reader.read(READ)
        if timed:
            times.append(time.perf_counter_ns() - start)
        require(restored == original[offset:offset + READ], f"rapidgzip read differs at {offset}")
    return times


def rapid_round(module, pair, paths, original, archive_bytes, index_bytes, offsets):
    in_memory = pair.startswith("bytesio-")
    source = io.BytesIO(archive_bytes) if in_memory else str(paths["archive_path"])
    kwargs = {"chunk_size": CHUNK}
    if pair.endswith("-1"):
        kwargs["parallelization"] = 1
    if in_memory:
        kwargs["io_read_method"] = module.IOReadMethod.LOCKED_READ_AND_SEEK
    expected_points = 4755 if pair == "native-pread-1" else 15500
    with module.RapidgzipFile(source, **kwargs) as reader:
        index_stream = io.BytesIO(index_bytes)
        t0 = time.perf_counter_ns()
        reader.import_index(index_stream)
        import_ns = time.perf_counter_ns() - t0
        require(reader.block_offsets_complete(), "rapidgzip import incomplete")
        points = reader.block_offsets()
        require(len(points) == expected_points, f"unexpected imported checkpoint count: {len(points)}")
        start = time.monotonic_ns()
        warm_queries = 0
        while time.monotonic_ns() - start < WARM_NS:
            trace(reader, original, offsets, False)
            warm_queries += len(offsets)
        warm_ns = time.monotonic_ns() - start
        require(warm_queries >= len(offsets) and warm_ns >= WARM_NS, "warm-up incomplete")
        samples = trace(reader, original, offsets, True)
        require(len(samples) == len(offsets) and min(samples) > 0, "invalid rapidgzip samples")
        return {"request_ns": samples, "index_import_ns": import_ns,
                "warm_queries": warm_queries, "warm_elapsed_ns": warm_ns}


def quantile(samples, metric):
    require(len(samples) == 1000 and all(type(value) is int and value > 0 for value in samples),
            "invalid request vector")
    values = sorted(samples)
    if metric == "p50":
        middle = len(values) // 2
        return Fraction(values[middle - 1] + values[middle], 2)
    return Fraction(values[(99 * len(values) + 99) // 100 - 1])


def summarize(rounds):
    expected = [(cycle, position, reader) for cycle in range(1, CYCLES + 1)
                for position, reader in enumerate(("H", "R", "R", "H"), 1)]
    require([(r["cycle"], r["position"], r["reader"]) for r in rounds] == expected, "ABBA receipt order differs")
    result = {}
    for metric in ("p50", "p99"):
        entry = {}
        for reader, positions in (("H", (1, 4)), ("R", (2, 3))):
            arms = [median(quantile(r["request_ns"], metric) for r in rounds
                           if r["reader"] == reader and r["position"] == position) for position in positions]
            gap = 2 * abs(arms[0] - arms[1]) / (arms[0] + arms[1])
            total = median(quantile(r["request_ns"], metric) for r in rounds if r["reader"] == reader)
            entry.update({f"{reader}_medians_ns": [float(a) for a in arms], f"{reader}_gap_pct": float(gap * 100),
                          f"{reader}_pass": gap <= AA_LIMIT, f"{reader}_ns": float(total)})
        entry["pass"] = entry["H_pass"] and entry["R_pass"]
        result[metric] = entry
    return result


def signal_timeout(_sig, _frame):
    raise TimeoutError("locked pair timeout")


def attempt(work, pair, number):
    signal.signal(signal.SIGTERM, signal_timeout)
    signal.signal(signal.SIGINT, signal_timeout)
    env_start = boundary()
    record = {**identity(work), "pair": pair, "attempt": number, "status": None,
              "start": env_start, "end": None, "rounds": [], "gates": None, "error": None,
              "index": "native-indexed-gzip" if pair == "native-pread-1" else "derived-gzi",
              "io_method": "LOCKED_READ_AND_SEEK" if pair.startswith("bytesio-") else "PREAD-default",
              "parallelization": 1 if pair.endswith("-1") else "omitted-default",
              "effective_available_cores": len(env_start["affinity"])}
    try:
        require(env_start["affinity"] == [CPU], "incorrect CPU affinity")
        if env_start["load1"] > LOAD_LIMIT:
            record["status"] = "WAIT"
            record["end"] = boundary()
        else:
            data, paths = manifest(work)
            verify_files(data, paths)
            import rapidgzip
            verify_rapidgzip(rapidgzip)
            original = paths["raw_path"].read_bytes()
            archive_bytes = paths["archive_path"].read_bytes() if pair.startswith("bytesio-") else None
            index_key = "native_index_path" if pair == "native-pread-1" else "derived_gzi_path"
            index_bytes = paths[index_key].read_bytes()
            offsets = read_offsets(paths["offsets_path"], len(original))
            record["start"] = boundary()
            if record["start"]["load1"] > LOAD_LIMIT:
                record["status"] = "WAIT"
                record["end"] = boundary()
            else:
                for cycle in range(1, CYCLES + 1):
                    for position, reader in enumerate(("H", "R", "R", "H"), 1):
                        result = ht_round(paths, offsets) if reader == "H" else rapid_round(
                            rapidgzip, pair, paths, original, archive_bytes, index_bytes, offsets)
                        record["rounds"].append({"cycle": cycle, "position": position, "reader": reader, **result})
                    print(f"{pair} attempt={number} cycle={cycle}/{CYCLES} byte-equal", flush=True)
                record["end"] = boundary()
                verify_files(data, paths)
                record["gates"] = summarize(record["rounds"])
                record["status"] = "CLEAN" if record["end"]["load1"] <= LOAD_LIMIT else "LOADED"
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, KeyError, TypeError) as exc:
        record["status"] = "ERROR"
        record["error"] = f"{type(exc).__name__}: {exc}"
        record["end"] = boundary()
    append_json(work / "raw.jsonl", record)
    gaps = "" if record["gates"] is None else " " + ", ".join(
        f"{m} H={g['H_gap_pct']:.3f}% R={g['R_gap_pct']:.3f}%" for m, g in record["gates"].items())
    print(f"{pair} attempt={number} {record['status']} load={record['start']['load1']}/{record['end']['load1']}{gaps}", flush=True)
    return 1 if record["status"] == "ERROR" else 0


def validate_record_identities(work, records):
    current = identity(work)
    require(all(all(row[k] == v for k, v in current.items()) for row in records), "receipt identity changed")


def selection(records, pair):
    own = [r for r in records if r["pair"] == pair]
    clean = [r for r in own if r["status"] == "CLEAN"]
    require(len(clean) <= MAX_CLEAN, "too many clean attempts")
    require(not any(r["status"] == "ERROR" for r in own), f"{pair} has ERROR receipt, diagnose before resume")
    if not clean:
        return None
    validate = [summarize(r["rounds"]) for r in clean]
    require(all(r["gates"] == gate for r, gate in zip(clean, validate)), "stored A/A gate differs")
    passed = [r for r in clean if all(g["pass"] for g in r["gates"].values())]
    if passed:
        require(len(clean) == 1 or passed == [clean[-1]], "clean pair repeated after acceptance")
        return passed[-1]
    if len(clean) >= MAX_CLEAN or sum(r["status"] == "LOADED" for r in own) >= MAX_LOADED:
        return clean[-1]
    return None


def run_pair(work, pair):
    records = read_raw(work)
    while True:
        validate_record_identities(work, records)
        selected = selection(records, pair)
        if selected is not None:
            return
        own = [r for r in records if r["pair"] == pair]
        if sum(r["status"] == "LOADED" for r in own) >= MAX_LOADED:
            return
        number = max((r["attempt"] for r in own), default=0) + 1
        command = ["bash", str(LOCK), "--timeout", "900", "--who", f"HW-RAPIDGZ-2 {pair}", "--",
                   "timeout", "--signal=TERM", "--kill-after=10s", "1770s", "taskset", "-c", str(CPU),
                   sys.executable, str(Path(__file__).resolve()), str(work), "_attempt", "--pair", pair,
                   "--attempt", str(number)]
        with (work / "lock.stderr").open("a", encoding="utf-8", newline="\n") as log:
            proc = subprocess.run(command, stderr=log, check=False)
            log.flush()
            os.fsync(log.fileno())
        new = read_raw(work)
        if len(new) == len(records) and proc.returncode == 3:
            edge = boundary()
            append_json(work / "raw.jsonl", {**identity(work), "pair": pair, "attempt": number,
                        "status": "WAIT", "start": edge, "end": edge, "rounds": [], "gates": None,
                        "error": None, "reason": "bench-lock wait timeout"})
            new = read_raw(work)
        require(len(new) == len(records) + 1 and new[-1]["pair"] == pair and new[-1]["attempt"] == number,
                f"locked attempt failed to record exactly one receipt (exit {proc.returncode})")
        latest = new[-1]
        require(latest["status"] in ("WAIT", "LOADED", "CLEAN", "ERROR"), "unexpected receipt status")
        if latest["status"] == "ERROR" or proc.returncode not in (0, 3):
            raise RuntimeError(f"{pair} attempt failed: {latest['error'] or proc.returncode}")
        records = new
        if latest["status"] in ("WAIT", "LOADED"):
            time.sleep(30)


def write_accepted(work):
    records = read_raw(work)
    validate_record_identities(work, records)
    pairs = {}
    for pair in PAIRS:
        own = [r for r in records if r["pair"] == pair]
        final = selection(records, pair)
        counts = {status: sum(r["status"] == status for r in own) for status in ("CLEAN", "LOADED", "WAIT")}
        if final is None:
            pairs[pair] = {"attempt": None, "status": "WITHHELD" if counts["LOADED"] >= MAX_LOADED else "PENDING",
                           "counts": counts, "metrics": {}}
            continue
        metrics = {m: {"pass": g["pass"], "H_ns": g["H_ns"] if g["pass"] else None,
                       "R_ns": g["R_ns"] if g["pass"] else None, "H_gap_pct": g["H_gap_pct"],
                       "R_gap_pct": g["R_gap_pct"]} for m, g in final["gates"].items()}
        n = sum(g["pass"] for g in metrics.values())
        pairs[pair] = {"attempt": final["attempt"], "status": "PASS" if n == 2 else "PARTIAL" if n else "WITHHELD",
                       "counts": counts, "metrics": metrics}
    out = {**identity(work), "pairs": pairs}
    path = work / "accepted.json"
    tmp = path.with_suffix(".json.tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(out, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    tmp.replace(path)
    print(json.dumps({key: value["status"] for key, value in pairs.items()}, sort_keys=True), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("phase", choices=("run", "_attempt"))
    parser.add_argument("--pair", choices=PAIRS)
    parser.add_argument("--attempt", type=int)
    args = parser.parse_args()
    work = args.work.resolve(strict=True)
    if args.phase == "_attempt":
        require(args.pair is not None and type(args.attempt) is int and args.attempt >= 1, "missing attempt arguments")
        return attempt(work, args.pair, args.attempt)
    require(args.attempt is None, "attempt only for internal worker")
    import fcntl
    with (work / "runner.lock").open("a+") as guard:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        manifest(work)
        for pair in ([args.pair] if args.pair else PAIRS):
            run_pair(work, pair)
            write_accepted(work)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError, ValueError, TypeError, KeyError) as exc:
        print(f"STOP: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
        sys.exit(1)
