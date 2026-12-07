#!/usr/bin/env python3
"""Verify the tc rates, added RTT and shaped NBD boundary reads."""

import json
import os
from pathlib import Path
import re
from statistics import median
import subprocess
import sys
import time

import nbd

import tcp_io as tcp

step0 = tcp.prior.step0
READ_SIZE = 1024 * 1024
READS = 64


def rtt_ms():
    ping = subprocess.check_output(["ping", "-n", "-c", "9", "-i", "0.05", "-W", "2", tcp.HOST], text=True)
    values = [float(value) for value in re.findall(r"time=([0-9.]+) ms", ping)]
    if len(values) != 9:
        raise ValueError("the loopback RTT probe lost packets")
    return median(values), values


def bulk_raw(work):
    with tcp.export(work, "raw") as (server, _), tcp.connection(server) as handle:
        buffers = [nbd.Buffer(READ_SIZE) for _ in range(READS)]
        tcp.workload.warm_core()
        start = time.perf_counter_ns()
        pending = set()
        sent = 0
        while sent < READS or pending:
            while sent < READS and len(pending) < 16:
                pending.add(handle.aio_pread(buffers[sent], sent * READ_SIZE))
                sent += 1
            if not handle.poll(15000):
                raise TimeoutError("bulk TCP NBD read stalled")
            for cookie in tuple(pending):
                if handle.aio_command_completed(cookie):
                    pending.remove(cookie)
        elapsed = time.perf_counter_ns() - start
    with (work / "trips.sqlite").open("rb") as raw:
        if any(buffer.to_bytearray() != raw.read(READ_SIZE) for buffer in buffers):
            raise ValueError("bulk NBD control returned different bytes")
    return elapsed


def observe(work, profile):
    namespace = tcp.enable_loopback(profile)
    tcp.adapt_prior()
    start = step0.edge()
    if step0.load_exceeds(start):
        return {"status": "WAIT", "start": start}
    began = time.monotonic_ns()
    median_rtt, samples = rtt_ms()
    before = tcp.tx_bytes()
    elapsed = bulk_raw(work)
    payload_bps = READS * READ_SIZE * 8e9 / elapsed
    after = tcp.tx_bytes()
    for variant in tcp.VARIANTS:
        with tcp.export(work, variant) as (server, _):
            tcp.prior.boundaries(work, server)
    row = {
        "start": start, "end": step0.edge(), "duration_ns": time.monotonic_ns() - began,
        "profile": profile, "namespace": namespace, "payload_bps": payload_bps,
        "bulk_tx_bytes": after - before, "median_rtt_ms": median_rtt, "ping_ms": samples,
        "qdisc": tcp.queue_stats(), "boundary_exports": list(tcp.VARIANTS),
    }
    if row["qdisc"].get("drops", 0):
        raise ValueError("tc dropped packets in the bulk or boundary control")
    row["status"] = "CLEAN" if step0.admits(row) else "LOADED"
    return row


def verify(work):
    path = work / "channel-receipts.jsonl"
    clean = {}
    for row in step0.ledger(path):
        if row["status"] != "CLEAN":
            continue
        profile = row["profile"]
        if (profile in clean or not step0.admits(row) or row["boundary_exports"] != list(tcp.VARIANTS)
                or row["qdisc"].get("drops", 0) > 0):
            raise ValueError(f"{profile}: invalid channel receipt")
        clean[profile] = row
    if clean.keys() != {*tcp.PROFILES, "unshaped"}:
        raise ValueError("the channel controls are incomplete")
    for profile, (_, rate, _) in tcp.PROFILES.items():
        bps = clean[profile]["payload_bps"]
        baseline = clean["unshaped"]["payload_bps"]
        if not (0.85 * min(rate, baseline) <= bps <= 1.04 * rate):
            raise ValueError(f"{profile}: bulk control {bps / 1e9:.3f} Gbit/s differs from configured {rate / 1e9:g}")
        if clean[profile]["qdisc"]["kind"] != "netem":
            raise ValueError(f"{profile}: missing netem")
    extra = clean["1g-rtt"]["median_rtt_ms"] - clean["1g"]["median_rtt_ms"]
    if not 0.14 <= extra <= 0.35:
        raise ValueError(f"added RTT was {extra:.3f} ms")
    return clean


def collect(work):
    path = work / "channel-receipts.jsonl"
    finished = {row["profile"] for row in step0.ledger(path) if row["status"] == "CLEAN"}
    for profile in ("unshaped", *tcp.PROFILES):
        while profile not in finished:
            command = ["flock", step0.LOCK, *tcp.isolated_command(sys.executable, __file__,
                        "observe", str(work), profile, pin=True)]
            obs = subprocess.run(command, capture_output=True, text=True, check=True)
            row = json.loads(obs.stdout)
            row["profile"] = profile
            step0.append(path, row)
            print("channel", profile, row["status"], row.get("payload_bps", 0), flush=True)
            if row["status"] == "CLEAN":
                finished.add(profile)
            else:
                time.sleep(20)
    verify(work)


if __name__ == "__main__":
    phase, path, *args = sys.argv[1:]
    work = Path(path).resolve()
    if phase == "collect":
        os.environ["NBD1_HOST_NETNS"] = os.readlink("/proc/self/ns/net")
        collect(work)
    elif phase == "observe":
        print(json.dumps(observe(work, args[0])))
    else:
        raise ValueError(phase)
