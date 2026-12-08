#!/usr/bin/env python3
"""Sample only the timed stock-decode loop under the normal host admission."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fast2-step1"))
from runner import LOCK, boundary, load1, record


def capture(binary, source, archive, result):
    before = boundary(0)
    if load1(before) >= 0.30:
        return {"status": "WAIT", "start": before}
    with tempfile.TemporaryDirectory(prefix="fast2-annotate-") as scratch:
        control, ack = [str(Path(scratch) / name) for name in ("control", "ack")]
        os.mkfifo(control)
        os.mkfifo(ack)
        control_fd = os.open(control, os.O_RDWR | os.O_NONBLOCK)
        ack_fd = os.open(ack, os.O_RDWR | os.O_NONBLOCK)
        try:
            proc = subprocess.run(
                ["perf", "record", "-N", "-e", "instructions:u", "-c", "1000033", "-D", "-1",
                 "--control", f"fifo:{control},{ack}", "-o", result, "--",
                 "taskset", "-c", "0", binary, "measure", source, archive, "stock", "1"],
                env={**os.environ, "LC_ALL": "C", "FAST2_PERF_CONTROL": control, "FAST2_PERF_ACK": ack},
                capture_output=True, text=True, timeout=35)
        finally:
            os.close(control_fd)
            os.close(ack_fd)
    after = boundary(0)
    status = "ERROR" if proc.returncode else "CLEAN" if load1(after) < 0.30 else "LOADED"
    return {"status": status, "start": before, "end": after, "stdout": proc.stdout, "stderr": proc.stderr}


def run(binary, source, archive, target):
    target = Path(target)
    log = target / "annotate-admission.jsonl"
    attempts = len(log.read_text().splitlines()) if log.exists() else 0
    while True:
        if load1(boundary(0)) >= 0.30:
            time.sleep(10)
            continue
        attempts += 1
        data = target / f"annotate-{attempts}.data"
        command = ["flock", LOCK, sys.executable, str(Path(__file__).resolve()), "locked",
                   binary, source, archive, str(data)]
        sample = json.loads(subprocess.check_output(command, text=True))
        record(log, {**sample, "attempt": attempts})
        if sample["status"] == "ERROR":
            raise RuntimeError(sample)
        if sample["status"] == "CLEAN":
            original, stored, iterations, seconds, speed, equal = sample["stdout"].strip().split("\t")
            if (int(original), int(stored), equal) != (211_947_520, 88_580_614, "byte-equal") or float(seconds) < 1:
                raise RuntimeError("sample violates the decode arbiter")
            data.rename(target / "stock-instructions.data")
            return
        time.sleep(10)


if __name__ == "__main__":
    if sys.argv[1] == "locked":
        print(json.dumps(capture(*sys.argv[2:])))
    else:
        run(*sys.argv[1:])
