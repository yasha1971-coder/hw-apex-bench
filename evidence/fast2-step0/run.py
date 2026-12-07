#!/usr/bin/env python3
"""Locked one-core timing and decode-only perf counters for FAST-2."""

import argparse
import datetime
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time


LOCK = "/run/lock/ovh-bench.lock"
PERF = {
    "core": "cycles:u,instructions:u,branches:u,branch-misses:u",
    "memory": "cycles:u,l2_fill_pending.l2_fill_busy:u,r0843:u,r4043:u",
    "dispatch": "cycles:u,stalled-cycles-backend:u,de_dis_dispatch_token_stalls1.load_queue_rsrc_stall:u",
}


def boundary(cpu):
    load = Path("/proc/loadavg").read_text().strip()
    try:
        khz = int(Path(f"/sys/devices/system/cpu/cpu{cpu}/cpufreq/scaling_cur_freq").read_text())
    except OSError:
        khz = None
    return {"utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "loadavg": load,
            "nproc": os.cpu_count(), "cpu_khz": khz}


def load1(data):
    return float(data["loadavg"].split()[0])


def locked(binary, source, archive, cpu, variant, counters, seconds):
    before = boundary(cpu)
    if load1(before) >= 0.30:
        return {"status": "WAIT", "start": before}
    command = ["taskset", "-c", str(cpu), binary, "measure", source, archive, variant, str(seconds)]
    if counters:
        with tempfile.TemporaryDirectory(prefix="fast2-perf-") as temp:
            ctl, ack = (str(Path(temp) / name) for name in ("control", "ack"))
            os.mkfifo(ctl)
            os.mkfifo(ack)
            # Keep both ends available during perf/child startup so neither open waits on the other.
            ctl_fd = os.open(ctl, os.O_RDWR | os.O_NONBLOCK)
            ack_fd = os.open(ack, os.O_RDWR | os.O_NONBLOCK)
            try:
                proc = subprocess.run(["perf", "stat", "-x", ";", "-D", "-1", "--control", f"fifo:{ctl},{ack}",
                                       "-e", PERF[counters], "--", *command],
                                      env={**os.environ, "LC_ALL": "C", "FAST2_PERF_CONTROL": ctl, "FAST2_PERF_ACK": ack},
                                      capture_output=True, text=True, timeout=35)
            finally:
                os.close(ctl_fd)
                os.close(ack_fd)
    else:
        proc = subprocess.run(command, capture_output=True, text=True, timeout=25)
    after = boundary(cpu)
    status = "ERROR" if proc.returncode else "CLEAN" if load1(after) < 0.30 else "LOADED"
    result = {"start": before, "end": after, "status": status}
    if proc.returncode:
        result.update(returncode=proc.returncode, stdout=proc.stdout, stderr=proc.stderr)
        return result
    original, stored, iterations, seconds, speed, equal = proc.stdout.strip().split("\t")
    result.update(original=int(original), stored=int(stored), iterations=int(iterations), seconds=float(seconds),
                  mbps=float(speed), equal=equal == "byte-equal")
    if counters:
        result.update(perf=proc.stderr, events=PERF[counters])
    return result


def record(log, record_data):
    with log.open("a") as stream:
        json.dump(record_data, stream, sort_keys=True)
        stream.write("\n")


def observe(options, stage, round_number, label, level, variant, counters=""):
    archive = options.archives / ("silesia-misa3" if variant == "misa" else f"silesia-ace{level}")
    key = {"stage": stage, "round": round_number, "label": label, "level": level, "variant": variant, "counters": counters}
    seconds = options.profile_seconds if counters else 1
    if options.log.exists():
        for line in options.log.read_text().splitlines():
            old = json.loads(line)
            if all(old.get(name) == value for name, value in key.items()) and old["status"] == "CLEAN":
                return old
    while True:
        if load1(boundary(options.cpu)) >= 0.30:
            time.sleep(12)
            continue
        command = ["flock", LOCK, sys.executable, str(Path(__file__).resolve()), "locked", str(options.binary),
                   str(options.source), str(archive), str(options.cpu), variant, counters, str(seconds)]
        result = json.loads(subprocess.check_output(command, text=True))
        record(options.log, {**key, **result})
        if result["status"] == "ERROR":
            raise RuntimeError(result)
        if result["status"] == "CLEAN":
            if not result["equal"] or result["seconds"] < seconds:
                raise RuntimeError("observation arbiter failed")
            print(stage, round_number, label, level, variant, counters, round(result["mbps"], 2), flush=True)
            return result
        time.sleep(12)


def run(options):
    if options.mode == "aa":
        passed = True
        for level in (1, 3):
            values = {"A": [], "B": []}
            for i in range(5):
                for label in ("AB" if i % 2 == 0 else "BA"):
                    values[label].append(observe(options, "aa", i + 1, label, level, "stock")["mbps"])
            a, b = (statistics.median(values[label]) for label in "AB")
            delta = abs(a - b) / ((a + b) / 2)
            print(f"A/A fast {level}: {a:.3f}, {b:.3f}, {delta:.4%}", flush=True)
            passed &= delta <= 0.02
        if not passed:
            raise RuntimeError("A/A exceeded 2%")
    elif options.mode == "speed":
        saved = [json.loads(line) for line in options.log.read_text().splitlines()]
        for level in (1, 3):
            a, b = [statistics.median(row["mbps"] for row in saved if row["stage"] == "aa" and row["level"] == level
                                     and row["label"] == label and row["status"] == "CLEAN") for label in "AB"]
            if abs(a - b) / ((a + b) / 2) > 0.02:
                raise RuntimeError("speed requires passing A/A")
        order = [(1, "stock"), (3, "k1"), (1, "k2"), (3, "k4"), (0, "misa"),
                 (3, "stock"), (1, "k1"), (3, "k2"), (1, "k4")]
        for i in range(5):
            offset = (2 * i) % len(order)
            for level, variant in order[offset:] + order[:offset]:
                observe(options, "speed", i + 1, variant, level, variant)
    else:
        for level in (1, 3):
            for variant in ("stock", options.profile_variant):
                for counters in PERF:
                    observe(options, "perf", 1, variant, level, variant, counters)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "locked":
        binary, source, archive, cpu, variant, counters, seconds = sys.argv[2:]
        print(json.dumps(locked(binary, source, archive, int(cpu), variant, counters, int(seconds))))
    else:
        parser = argparse.ArgumentParser()
        parser.add_argument("mode", choices=("aa", "speed", "perf"))
        for key in ("binary", "source", "archives", "log"):
            parser.add_argument(key, type=Path)
        parser.add_argument("--cpu", type=int, default=0)
        parser.add_argument("--profile-variant", choices=("k1", "k2", "k4"), default="k2")
        parser.add_argument("--profile-seconds", type=int, choices=(1, 3), default=1)
        run(parser.parse_args())
