#!/usr/bin/env python3
"""Host-side admission, resumable collection and VM shutdown."""

import argparse
import csv
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import time
import uuid

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "nbd1-step0"))
from admission import admits, edge, is_long, load_exceeds, long_start_ok

RATES = (100_000_000, 250_000_000)
EXPORTS = ("raw", "ace7", "zstd3")
KINDS = {"point": 1000, "range": 100, "aggregate": 1}
ROUNDS = 5
LOCK = "/run/lock/ovh-bench.lock"
RAW_SHA = "1cab652605d1b9538c54b1a2bac05965d7cbc18570ad2c7034adbbc1c7aa8e7c"


def ledger(path):
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def append(path, row):
    with path.open("a") as out:
        out.write(json.dumps(row, separators=(",", ":"), allow_nan=False) + "\n")
        out.flush()
        os.fsync(out.fileno())


def guest_pid(work):
    pid = int((work / "qemu.pid").read_text())
    if not Path(f"/proc/{pid}/comm").read_text().startswith("qemu-system-x86"):
        raise ValueError("the VM pid no longer belongs to QEMU")
    args = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
    if (f"file={work}/data.ext4,format=raw,if=virtio,readonly=on,cache=none".encode() not in args or
            os.sched_getaffinity(pid) != {0}):
        raise ValueError("unexpected data drive or host CPU affinity")
    return pid


def ready(work):
    guest_pid(work)
    state = json.loads((work / "exchange/ready.json").read_text())
    if state["nr_cpu"] != 1 or state["kernel"] != os.uname().release or "io" not in state["controllers"].split():
        raise ValueError("the guest does not meet the CPU, kernel or IO contract")
    if (state["sqlite"], state["nbd"], state["nbdkit"]) != ("3.37.2", "1.10.5", "nbdkit 1.24.1"):
        raise ValueError("the guest runtime differs from Step 3")
    return state


def rpc(work, action, **attrs):
    pid = guest_pid(work)
    token = uuid.uuid4().hex
    directory = work / "exchange"
    temp = directory / (token + ".command")
    temp.write_text(json.dumps({"token": token, "action": action, **attrs}) + "\n")
    temp.replace(directory / "command.json")
    result = directory / (token + ".json")
    deadline = time.monotonic() + 600
    while not result.exists():
        if not Path(f"/proc/{pid}").exists():
            raise RuntimeError("Step 5 VM exited. See guest-console.log.")
        if time.monotonic() >= deadline:
            raise TimeoutError(f"VM RPC {action} did not finish")
        time.sleep(0.10)
    return json.loads(result.read_text())


def qualify(work):
    state = ready(work)
    stamp = work / "controls.tsv"
    if stamp.exists():
        return validate_controls(work)
    header = ("export", "size_bytes", "archive_sha256", "export_sha256", "boundary_reads", "integrity_check")
    out = ["\t".join(header)]
    for variant in EXPORTS:
        row = rpc(work, "qualify", export=variant)
        if not row["ok"]:
            raise ValueError(row["error"])
        out.append("\t".join(str(row[k]) for k in header))
        print(variant, "boundary / full SHA-256 / integrity_check PASS", flush=True)
    scratch = stamp.with_suffix(".part")
    scratch.write_text("\n".join(out) + "\n")
    scratch.replace(stamp)
    (work / "guest.json").write_text(json.dumps(state, indent=2) + "\n")
    return validate_controls(work)


def validate_controls(work):
    with (work / "controls.tsv").open() as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    if len(rows) != len(EXPORTS) or {r["export"] for r in rows} != set(EXPORTS):
        raise ValueError("the three full export controls are required")
    if any(r["export_sha256"] != RAW_SHA or r["boundary_reads"] != "ok" or r["integrity_check"] != "ok" for r in rows):
        raise ValueError("the guest export controls failed")
    return rows


def observe(work, action, rate, variant=None, round_id=None, kind=None, expected_long=False):
    start = edge()
    if load_exceeds(start) or (expected_long and not long_start_ok(start)):
        return {"status": "WAIT", "start": start}
    began = time.monotonic_ns()
    params = {} if action == "probe" else {"export": variant, "round": round_id, "kind": kind}
    result = rpc(work, action, rate=rate, **params)
    row = {"start": start, "end": edge(), "duration_ns": time.monotonic_ns() - began, **result}
    row["status"] = ("CLEAN" if admits(row) else "LOADED") if result["ok"] else "FAILED"
    return row


def verified(path):
    rows = {}
    for row in ledger(path):
        if row["status"] != "CLEAN":
            continue
        key = tuple(row[name] for name in ("lane", "rate", "round", "export", "kind"))
        if (key in rows or not row["ok"] or not admits(row) or
                len(row["times_ns"]) != KINDS[row["kind"]] or min(row["times_ns"]) <= 0 or
                row["resident_before_open"] != 0 or row["resident_before_queries"] != 0 or
                row["query_device_bytes"] <= 0 or row["query_bytes"] <= 0 or
                f" rbps={row['rate']} " not in row["io_max"]):
            raise ValueError(f"invalid CLEAN receipt for {key}")
        rows[key] = row
    return rows


def summarize(rows, kind):
    if len(rows) != ROUNDS or any(len(row["times_ns"]) != KINDS[kind] for row in rows):
        raise ValueError("expected five complete observations")
    flat = sorted(value for row in rows for value in row["times_ns"])
    result = {
        "p50_ns": median(flat),
        "p99_ns": flat[(99 * len(flat) + 99) // 100 - 1],
        "batch_ns": median(sum(row["times_ns"]) for row in rows),
        "total_ns": sum(flat),
    }
    for field in ("query_bytes", "query_device_bytes", "startup_bytes", "startup_device_bytes",
                  "startup_ns", "schema_bytes"):
        result[field] = median(row[field] for row in rows)
    result["total_device_bytes"] = median(row["query_device_bytes"] + row["startup_device_bytes"] for row in rows)
    return result


def reduce_lane(samples, lane, rate, variant, kind):
    return summarize([samples[(lane, rate, i, variant, kind)] for i in range(ROUNDS)], kind)


def aa_gate(samples, rate):
    spreads = {}
    for kind in KINDS:
        lanes = [reduce_lane(samples, lane, rate, "raw", kind) for lane in ("aa-a", "aa-b")]
        for field, cap in (("p50_ns", 0.05), ("p99_ns", 0.10), ("batch_ns", 0.05)):
            lo, hi = sorted(value[field] for value in lanes)
            spreads[f"{kind}.{field}"] = {"fraction": hi / lo - 1, "limit": cap}
    return spreads


def verified_probes(work):
    samples = {}
    for row in ledger(work / "io-probes.jsonl"):
        if row["status"] != "CLEAN":
            continue
        rate = row["rate"]
        if (rate in samples or not row["ok"] or not admits(row) or
                f" rbps={rate} " not in row["io_max"] or not 0.85 * rate <= row["bps"] <= 1.05 * rate):
            raise ValueError(f"invalid io.max receipt for {rate}")
        samples[rate] = row
    return samples


def collect(work):
    qualify(work)
    path = work / "receipts.jsonl"
    samples = verified(path)
    probes = verified_probes(work)
    long_cases = {(r["rate"], r["export"], r["kind"]) for r in ledger(path) if is_long(r)}

    def try_sample(action, rate, variant=None, round_id=None, kind=None):
        args = ["flock", LOCK, sys.executable, __file__, action, str(work), str(rate)]
        if action == "observe":
            args += [variant, str(round_id), kind]
            if (rate, variant, kind) in long_cases:
                args.append("long")
        result = subprocess.run(args, text=True, capture_output=True, check=True)
        return json.loads(result.stdout)

    def sample(lane, rate, i, variant, kind):
        key = lane, rate, i, variant, kind
        while key not in samples:
            row = try_sample("observe", rate, variant, i, kind)
            row.update(lane=lane, rate=rate, round=i, export=variant, kind=kind)
            append(path, row)
            print(lane, rate, i + 1, variant, kind, row["status"], flush=True)
            if row["status"] == "FAILED":
                raise ValueError(row["error"])
            if is_long(row):
                long_cases.add((rate, variant, kind))
            if row["status"] == "CLEAN":
                samples[key] = row
            else:
                time.sleep(20)

    for rate in RATES:
        while rate not in probes:
            row = try_sample("probe", rate)
            row["rate"] = rate
            append(work / "io-probes.jsonl", row)
            print("io.max", rate, row["status"], row.get("bps"), flush=True)
            if row["status"] == "FAILED":
                raise ValueError(row["error"])
            if row["status"] == "CLEAN":
                probes[rate] = row
            else:
                time.sleep(20)
    for rate in RATES:
        for i in range(ROUNDS):
            lanes = ("aa-a", "aa-b") if i % 2 == 0 else ("aa-b", "aa-a")
            for kind in KINDS:
                for lane in lanes:
                    sample(lane, rate, i, "raw", kind)
        got = aa_gate(samples, rate)
        (work / f"aa-{rate}.json").write_text(json.dumps(got, indent=2) + "\n")
        failed = {k: v for k, v in got.items() if v["fraction"] > v["limit"]}
        if failed:
            raise ValueError(f"{rate} A/A exceeded the registered limits: {failed}")
        print(rate, "A/A PASS", flush=True)
        for i in range(ROUNDS):
            order = EXPORTS[i % len(EXPORTS):] + EXPORTS[:i % len(EXPORTS)]
            for variant in (order if i % 2 == 0 else order[::-1]):
                for kind in KINDS:
                    sample("grid", rate, i, variant, kind)
    print("NBD-1 step 5 complete", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("qualify", "collect", "probe", "observe", "shutdown"))
    parser.add_argument("work", type=Path)
    parser.add_argument("args", nargs="*")
    args = parser.parse_args()
    work = args.work.resolve()
    if args.phase == "qualify":
        qualify(work)
    elif args.phase == "collect":
        collect(work)
    elif args.phase == "probe":
        print(json.dumps(observe(work, "probe", int(args.args[0]))))
    elif args.phase == "observe":
        limit, variant, i, kind, *hint = args.args
        print(json.dumps(observe(work, "observe", int(limit), variant, int(i), kind, hint == ["long"])))
    else:
        print(json.dumps(rpc(work, "shutdown")))
