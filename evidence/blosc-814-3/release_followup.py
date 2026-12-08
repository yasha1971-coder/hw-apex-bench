"""Pair the old C-Blosc2 pin and 3.9.1 on the inputs used for issue #814."""

import argparse
import csv
from fractions import Fraction
from itertools import product
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import time

BASE = Path(__file__).resolve().parents[1] / "blosc-814"
sys.path.insert(0, str(BASE))
from run import LOCK, edge, is_loaded, sha

CODECS = ("lz4", "blosclz", "zstd")
VERSIONS = ("34faca6", "3.9.1")
TERRAIN_SHA = "b891286f6f6de94b873d3140290356295344fd899447092cd8a65abab29ca65b"
KINDS = ("C-Blosc 1.21.6 shuffle", "shuffle", "shuffle+bytedelta")


def rates(n, point):
    samples = point["rounds"]
    if min(point["warm_ns"]) < 250_000_000 or len(samples) != 5 or any(
        min(row[::2]) < 20_000_000 or min(row[1::2]) < 1 for row in samples
    ):
        raise ValueError("timing receipt does not meet warmup and round thresholds")
    return [Fraction(n * 1000) / median(Fraction(*row[i:i + 2]) for row in samples) for i in (0, 2)]


def call(work, dataset, codec, level, block, mode, version):
    library1, old, new = (work / "libraries").read_text().splitlines()
    env = {key: value for key, value in os.environ.items() if not key.startswith("BLOSC")}
    args = (work / "bench", library1, old if version == "34faca6" else new, work / f"{dataset}.bin",
            2, level, codec, block * 1024, mode)
    return json.loads(subprocess.check_output(list(map(str, args)), env=env, timeout=240))


def observed(work, mode, dataset, codec, level, block, order):
    if os.sched_getaffinity(0) != {0}:
        raise ValueError("pin to CPU0")
    start = edge()
    if is_loaded(start):
        return {"status": "WAIT", "start": start}
    payload = {version: call(work, dataset, codec, level, block, mode, version) for version in order}
    end = edge()
    return dict(status="LOADED" if is_loaded(end) else "CLEAN", start=start, end=end, data=payload)


def tasks():
    for codec, mode in product(CODECS, ("aa-v2", "aa-delta")):
        yield mode, "seed0", codec, 5, 0, ("3.9.1",)
    for i, (dataset, codec, level, block) in enumerate(product(("seed0", "terrain"), CODECS, (1, 5, 9), (0, 256))):
        yield "run", dataset, codec, level, block, VERSIONS if i % 2 == 0 else VERSIONS[::-1]


def check_inputs(work):
    declared = json.loads((BASE / "inputs.json").read_text())
    expected = {"seed0": declared["input-1MiB-u2.bin"], "terrain": TERRAIN_SHA}
    if any(sha(work / f"{dataset}.bin") != digest for dataset, digest in expected.items()):
        raise ValueError("input differs from the accepted BLOSC-814-2 data")


def verify(work):
    check_inputs(work)
    for mode, dataset, codec, level, block, order in tasks():
        if mode != "run":
            continue
        receipts = [call(work, dataset, codec, level, block, "verify", version) for version in order]
        if receipts[0]["points"][0] != receipts[1]["points"][0]:
            raise ValueError("C-Blosc 1 control drift between loaded libraries")


def collect(work):
    check_inputs(work)
    path = work / "receipts.jsonl"
    accepted = {tuple(row["task"]) for row in map(json.loads, path.read_text().splitlines())
                if row["status"] == "CLEAN"} if path.is_file() else set()
    for mode, dataset, codec, level, block, order in tasks():
        task = (mode, dataset, codec, level, block)
        if task in accepted:
            continue
        attempts = 0
        while attempts < 3:
            command = ("flock", LOCK, "taskset", "-c", "0", sys.executable, __file__, work, "observe", *task, *order)
            receipt = json.loads(subprocess.check_output(list(map(str, command)), timeout=360))
            if receipt["status"] == "CLEAN" and mode != "run":
                data = receipt["data"]["3.9.1"]
                left, right = (rates(data["input_bytes"], p) for p in data["points"])
                spread = [max(x, y) / min(x, y) - 1 for x, y in zip(left, right, strict=True)]
                receipt["spread"] = list(map(float, spread))
                if any(gap > Fraction(5, 100) for gap in spread):
                    receipt["status"] = "AA_FAIL"
            receipt["task"] = task
            with path.open("a") as file:
                file.write(json.dumps(receipt) + "\n")
            if receipt["status"] == "CLEAN":
                print(*task, "CLEAN", flush=True)
                break
            if receipt["status"] != "WAIT":
                attempts += 1
            time.sleep(15)
        else:
            raise RuntimeError(f"exhausted admission or A/A for {task}")


def reduce(work, output):
    raw = [row for row in map(json.loads, (work / "receipts.jsonl").read_text().splitlines())
           if row["status"] == "CLEAN"]
    expected = {task[:5] for task in tasks()}
    if len(raw) != len(expected) or {tuple(row["task"]) for row in raw} != expected:
        raise ValueError("incomplete or duplicated clean grid")
    aa = max(gap for row in raw if row["task"][0] != "run" for gap in row["spread"])
    with output.open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(("dataset", "codec", "clevel", "requested_KiB", "library", "filter", "input_bytes",
                         "block_bytes", "chunk_bytes", "compression_MB_s", "decompression_MB_s", "ratio"))
        for row in raw:
            mode, *cell = row["task"]
            if mode != "run":
                continue
            for version in VERSIONS:
                data = row["data"][version]
                n = data["input_bytes"]
                for kind, point in zip(KINDS, data["points"], strict=True):
                    if kind == KINDS[0] and version == "3.9.1":
                        continue
                    speed = rates(n, point)
                    writer.writerow((*cell, "C-Blosc 1.21.6" if kind == KINDS[0] else version,
                                     "shuffle" if kind == KINDS[0] else kind, n, point["block"], point["bytes"],
                                     *(f"{float(v):.6f}" for v in speed), f"{n/point['bytes']:.9f}"))
    print(f"A/A worst={aa:.4%}; clean grid points={len(expected) - 6}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("action", choices=("verify", "collect", "observe", "reduce"))
    parser.add_argument("args", nargs="*")
    args = parser.parse_args()
    work = args.work.resolve()
    if args.action == "observe":
        mode, dataset, codec, level, block, *order = args.args
        print(json.dumps(observed(work, mode, dataset, codec, int(level), int(block), order)))
    elif args.action == "reduce":
        reduce(work, Path(args.args[0]))
    elif args.action == "verify":
        verify(work)
    else:
        collect(work)
