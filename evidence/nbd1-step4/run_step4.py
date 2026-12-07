#!/usr/bin/env python3
"""Replay Step 3 query vectors and QD16 under four TCP channel profiles."""

import argparse
from collections import Counter
import csv
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import time

import probe
import tcp_io as tcp

step0 = tcp.prior.step0
workload = tcp.workload
WORKLOADS = (*workload.COUNTS, "qd16")
QUEUE_PAYLOAD = workload.PAGE * workload.QUEUE_READS


def verify_controls(work):
    with (work / "controls.tsv").open() as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    if len(rows) != len(tcp.VARIANTS) or {r["export"] for r in rows} != set(tcp.VARIANTS):
        raise ValueError("the four TCP round trip controls are required")
    for row in rows:
        if (row["export_sha256"] != step0.RAW_SHA or row["boundary_reads"] != "ok" or
                row["integrity_check"] != "ok"):
            raise ValueError(f"{row['export']}: TCP round trip control failed")
    pins = {}
    for line in (work / "step3-evidence.sha256").read_text().splitlines():
        sha, name = line.split()
        if name in ("plans.json", "expected.json.gz"):
            pins[name] = sha
    if len(pins) != 2 or any(tcp.prior.fingerprint(work / name) != sha for name, sha in pins.items()):
        raise ValueError("Step 3 SQL fixtures differ")
    if tcp.prior.fingerprint(work / "traces.json") != tcp.prior.step2.TRACE_SHA:
        raise ValueError("Step 3 NBD trace differs")


def observe(work, profile, variant, round_id, kind, expected_long):
    if os.sched_getaffinity(0) != {0}:
        raise ValueError("observer must be pinned to CPU0")
    namespace = tcp.enable_loopback(profile)
    tcp.adapt_prior()
    start = step0.edge()
    if step0.load_exceeds(start) or (expected_long and not step0.long_start_ok(start)):
        return {"status": "WAIT", "start": start}
    if variant == "xz64" and kind == "aggregate" and float(start["loadavg"].split()[0]) > 0.30:
        return {"status": "WAIT", "start": start, "reason": "leave load headroom for xz"}
    if profile == "100m" and kind == "aggregate" and variant != "xz64":
        retries = sum(row["status"] == "LOADED" and row["profile"] == profile and
                      row["round"] == round_id and row["export"] == variant and row["workload"] == kind
                      for row in step0.ledger(work / "receipts.jsonl"))
        start_limit = 0.45 if retries >= 2 else 0.80
        if float(start["loadavg"].split()[0]) > start_limit:
            return {"status": "WAIT", "start": start, "start_limit": start_limit,
                    "reason": "leave load headroom for the 100 Mbit/s scan"}
    began = time.monotonic_ns()
    before = tcp.tx_bytes()
    try:
        if kind == "qd16":
            times = [workload.read_queue(work, variant, workload.offsets_for(work, round_id), 16)]
        else:
            plan = json.loads((work / "plans.json").read_text())[round_id][kind]
            expected = json.loads((work / "expected.json").read_text())[round_id][kind]
            times = workload.read_sql(work, variant, kind, plan, expected)
    except Exception as error:
        return {"status": "FAILED", "start": start, "end": step0.edge(),
                "error": f"{type(error).__name__}: {error}"}
    end = tcp.tx_bytes()
    qdisc = tcp.queue_stats()
    row = {
        "start": start, "end": step0.edge(), "duration_ns": time.monotonic_ns() - began,
        "times_ns": times, "tx_bytes": end - before, "qdisc_drops": qdisc.get("drops", 0),
        "qdisc": qdisc["kind"], "namespace": namespace,
    }
    if kind == "qd16":
        row["verified_reply_payload_bytes"] = QUEUE_PAYLOAD
    if row["qdisc_drops"]:
        row["status"] = "DROPPED"
    else:
        row["status"] = "CLEAN" if step0.admits(row) else "LOADED"
    return row


def observe_xz_series(work, rounds):
    if os.sched_getaffinity(0) != {0} or len(rounds) < 3 or len(set(rounds)) != len(rounds):
        raise ValueError("the long xz comparison needs CPU0 and at least three distinct round IDs")
    namespace = tcp.enable_loopback("100m")
    tcp.adapt_prior()
    start = step0.edge()
    if not step0.long_start_ok(start):
        return {"status": "WAIT", "start": start, "rounds": rounds}
    began = time.monotonic_ns()
    plans = json.loads((work / "plans.json").read_text())
    expected = json.loads((work / "expected.json").read_text())
    data = []
    try:
        for i in rounds:
            before = tcp.tx_bytes()
            values = workload.read_sql(work, "xz64", "aggregate", plans[i]["aggregate"],
                                       expected[i]["aggregate"])
            item = {"round": i, "times_ns": values, "tx_bytes": tcp.tx_bytes() - before}
            data.append(item)
            step0.append(work / "xz-series-progress.jsonl", item)
    except Exception as error:
        return {"status": "FAILED", "start": start, "end": step0.edge(), "rounds": rounds,
                "error": f"{type(error).__name__}: {error}", "group_results": data}
    qdisc = tcp.queue_stats()
    row = {
        "start": start, "end": step0.edge(), "duration_ns": time.monotonic_ns() - began,
        "group_results": data, "rounds": rounds, "qdisc_drops": qdisc.get("drops", 0),
        "qdisc": qdisc["kind"], "namespace": namespace,
    }
    if row["qdisc_drops"]:
        row["status"] = "DROPPED"
    elif not step0.is_long(row):
        row.update(status="FAILED", error="the registered long xz series did not exceed five minutes")
    else:
        row["status"] = "CLEAN" if step0.admits(row) else "LOADED"
    return row


def logical_clean(path):
    for row in step0.ledger(path):
        if row["status"] != "CLEAN":
            continue
        if "group_results" not in row:
            yield row
            continue
        ids = [r["round"] for r in row["group_results"]]
        if (row["lane"], row["profile"], row["export"], row["workload"]) != ("grid", "100m", "xz64", "aggregate"):
            raise ValueError("unexpected grouped observation")
        if ids != row["rounds"] or len(ids) < 3 or len(set(ids)) != len(ids) or not step0.is_long(row):
            raise ValueError("incomplete or short grouped xz observation")
        for item in row["group_results"]:
            yield {**row, **item}


def verified(path):
    rows = {}
    for row in logical_clean(path):
        key = tuple(row[name] for name in ("lane", "profile", "round", "export", "workload"))
        kind = row["workload"]
        if (key in rows or not step0.admits(row) or any(row[b]["nproc"] != 1 for b in ("start", "end")) or
                len(row["times_ns"]) != workload.COUNTS.get(kind, 1) or min(row["times_ns"]) <= 0 or
                row["qdisc"] != "netem" or row["qdisc_drops"] or row["tx_bytes"] <= 0):
            raise ValueError(f"invalid CLEAN receipt for {key}")
        if kind == "qd16" and (row["verified_reply_payload_bytes"] != QUEUE_PAYLOAD or row["tx_bytes"] < QUEUE_PAYLOAD):
            raise ValueError(f"{key}: TCP and NBD byte counts differ")
        rows[key] = row
    return rows


def reduce(rows, kind):
    vectors = [row["times_ns"] for row in rows]
    points = sorted(t for vector in vectors for t in vector)
    sizes = [row["tx_bytes"] for row in rows]
    result = {"tx_bytes": median(sizes), "tx_min": min(sizes), "tx_max": max(sizes)}
    if kind == "qd16":
        result["mb_s"] = median(QUEUE_PAYLOAD * 1000 / t for t in points)
        return result
    result.update(p50_ns=median(points), p99_ns=points[(99 * len(points) + 99) // 100 - 1],
                  sum_ns=sum(points), batch_ns=median(sum(vector) for vector in vectors))
    return result


def reduce_lane(samples, lane, profile, variant, kind):
    return reduce([samples[(lane, profile, i, variant, kind)] for i in range(step0.ROUNDS)], kind)


def aa_kinds(profile):
    return WORKLOADS if profile == "10g" else ("point", "range", "qd16")


def aa_gate(samples, profile):
    spreads = {}
    for kind in aa_kinds(profile):
        values = [reduce_lane(samples, lane, profile, "ace7", kind) for lane in ("aa-a", "aa-b")]
        checks = {"mb_s": 0.05} if kind == "qd16" else {"p50_ns": 0.05, "p99_ns": 0.10, "batch_ns": 0.05}
        for field, limit in checks.items():
            low, high = sorted(result[field] for result in values)
            spreads[f"{kind}.{field}"] = {"fraction": high / low - 1, "limit": limit}
    return spreads


def collect(work):
    verify_controls(work)
    probe.verify(work)
    path = work / "receipts.jsonl"
    samples = verified(path)
    long_cases = {(r["profile"], r["export"], r["workload"]) for r in step0.ledger(path) if step0.is_long(r)}

    def sample(lane, profile, round_id, variant, kind, defer=False):
        key = lane, profile, round_id, variant, kind
        runtime = profile, variant, kind
        while key not in samples:
            args = [sys.executable, __file__, "observe", str(work), profile, variant, str(round_id), kind]
            if runtime in long_cases:
                args.append("long")
            command = ["flock", step0.LOCK, *tcp.isolated_command(*args, pin=True)]
            obs = subprocess.run(command, capture_output=True, text=True, check=True)
            row = json.loads(obs.stdout)
            row.update(lane=lane, profile=profile, round=round_id, export=variant, workload=kind)
            step0.append(path, row)
            print(lane, profile, round_id + 1, variant, kind, row["status"], flush=True)
            if row["status"] in ("FAILED", "DROPPED"):
                raise ValueError(row.get("error", row["status"]))
            if step0.is_long(row):
                long_cases.add(runtime)
            if row["status"] == "CLEAN":
                samples[key] = row
            elif defer:
                return
            else:
                time.sleep(20)

    def finish_xz_series(rounds):
        while True:
            args = [sys.executable, __file__, "xz-series", str(work), *map(str, rounds)]
            command = ["flock", step0.LOCK, *tcp.isolated_command(*args, pin=True)]
            obs = subprocess.run(command, capture_output=True, text=True, check=True)
            row = json.loads(obs.stdout)
            row.update(lane="grid", profile="100m", export="xz64", workload="aggregate")
            step0.append(path, row)
            print("grid 100m xz64 aggregate series", row["status"], flush=True)
            if row["status"] in ("FAILED", "DROPPED"):
                raise ValueError(row.get("error", row["status"]))
            if row["status"] == "CLEAN":
                return
            time.sleep(20)

    for profile in tcp.PROFILES:
        for i in range(step0.ROUNDS):
            lanes = ("aa-a", "aa-b") if i % 2 == 0 else ("aa-b", "aa-a")
            for kind in aa_kinds(profile):
                for lane in lanes:
                    sample(lane, profile, i, "ace7", kind)
        spreads = aa_gate(samples, profile)
        (work / f"aa-{profile}.json").write_text(json.dumps(spreads, indent=2) + "\n")
        failed = {k: v for k, v in spreads.items() if v["fraction"] > v["limit"]}
        if failed:
            raise ValueError(f"{profile} A/A exceeded the registered limits: {failed}")
        print(profile, "A/A PASS", flush=True)

    for profile in tcp.PROFILES:
        for i in range(step0.ROUNDS):
            rot = i % len(tcp.VARIANTS)
            variants = tcp.VARIANTS[rot:] + tcp.VARIANTS[:rot]
            for variant in (variants if i % 2 == 0 else variants[::-1]):
                for kind in WORKLOADS:
                    sample("grid", profile, i, variant, kind, defer=kind == "aggregate" and variant == "xz64")
        pending = [i for i in range(step0.ROUNDS) if ("grid", profile, i, "xz64", "aggregate") not in samples]
        if profile == "100m" and len(pending) >= 3:
            finish_xz_series(pending)
        else:
            for i in pending:
                sample("grid", profile, i, "xz64", "aggregate")
    print("NBD-1 step 4 complete", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("collect", "observe", "xz-series"))
    parser.add_argument("work", type=Path)
    parser.add_argument("args", nargs="*")
    args = parser.parse_args()
    work = args.work.resolve()
    if args.phase == "observe":
        profile, variant, round_id, kind, *hint = args.args
        print(json.dumps(observe(work, profile, variant, int(round_id), kind, hint == ["long"])))
    elif args.phase == "xz-series":
        print(json.dumps(observe_xz_series(work, list(map(int, args.args)))))
    else:
        os.environ["NBD1_HOST_NETNS"] = os.readlink("/proc/self/ns/net")
        collect(work)
