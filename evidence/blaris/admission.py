"""CROWN-1 admission reused from the CROWN-3 evidence collector (cfeb39c)."""

from datetime import datetime
import os
from pathlib import Path
import subprocess
import time

LONG_NS = 300_000_000_000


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
