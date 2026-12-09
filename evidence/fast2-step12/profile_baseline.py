#!/usr/bin/env python3
"""Capture decode-only retired-instruction samples from the frozen A decoder."""

from collections import Counter
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fast2-step0"))
from run import LOCK, boundary, load1, record


def command(bench, source, archive):
    return ["taskset", "-c", "0", str(bench), "measure", str(source), str(archive), "wide", "2"]


def sample(bench, source, archive, work):
    raw = work / "baseline.data"
    log = work / "profile-attempts.jsonl"
    with open(LOCK, "r") as lock:
        while True:
            if load1(boundary(0)) >= 0.30:
                time.sleep(8)
                continue
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                before = boundary(0)
                if load1(before) >= 0.30:
                    record(log, {"start": before, "status": "WAIT"})
                    continue
                with tempfile.TemporaryDirectory(dir=work, prefix="perf-") as temp:
                    ctl, ack = (str(Path(temp) / name) for name in ("control", "ack"))
                    os.mkfifo(ctl)
                    os.mkfifo(ack)
                    ctl_fd = os.open(ctl, os.O_RDWR | os.O_NONBLOCK)
                    ack_fd = os.open(ack, os.O_RDWR | os.O_NONBLOCK)
                    try:
                        result = subprocess.run(
                            ["perf", "record", "-o", str(raw), "-D", "-1", "--control", f"fifo:{ctl},{ack}",
                             "-e", "instructions:u", "-c", "40001", "--", *command(bench, source, archive)],
                            env={**os.environ, "LC_ALL": "C", "FAST2_PERF_CONTROL": ctl, "FAST2_PERF_ACK": ack},
                            capture_output=True, text=True, timeout=40,
                        )
                    finally:
                        os.close(ctl_fd)
                        os.close(ack_fd)
                after = boundary(0)
                status = "ERROR" if result.returncode else "CLEAN" if load1(after) < 0.30 else "LOADED"
                record(log, {"start": before, "end": after, "status": status, "stdout": result.stdout,
                             "stderr": result.stderr, "exit_code": result.returncode})
                if result.returncode:
                    raise RuntimeError(result.stderr)
                if status == "CLEAN":
                    if not result.stdout.rstrip().endswith("\tbyte-equal"):
                        raise RuntimeError("profile did not restore original bytes")
                    break
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)
            time.sleep(8)

    symbols = subprocess.check_output(["nm", "-n", str(bench)], text=True)
    names = [(int(line.split()[0], 16), line.split()[2]) for line in symbols.splitlines()
             if len(line.split()) == 3 and "wide_copy_decode" in line.split()[2]]
    if len(names) != 1:
        raise ValueError(f"unexpected decoder symbols: {names}")
    start, symbol = names[0]
    disasm = subprocess.check_output(["objdump", "-d", "-w", f"--disassemble={symbol}", str(bench)], text=True)
    (work / "baseline-disassembly.txt").write_text(
        "\n".join(line.rstrip() for line in disasm.replace(str(bench), "bench").splitlines()) + "\n"
    )
    script = subprocess.check_output(["perf", "script", "-i", str(raw), "-F", "ip,sym,symoff,dso"], text=True)
    sites = Counter()
    total = 0
    for line in script.splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        total += 1
        match = re.search(r"wide_copy_decode.*?\+0x([0-9a-f]+)", line)
        if match:
            sites[start + int(match[1], 16)] += 1
    if not sites or total < 1000:
        raise RuntimeError(f"missing decode samples: total={total}, decoder={sum(sites.values())}")
    (work / "baseline-sites.tsv").write_text(
        f"total\t{total}\ndecoder\t{sum(sites.values())}\n"
        + "".join(f"{address:x}\t{count}\n" for address, count in sorted(sites.items()))
    )
    print(json.dumps({"total": total, "decoder": sum(sites.values())}))


if __name__ == "__main__":
    sample(*(Path(argument).resolve() for argument in sys.argv[1:]))
