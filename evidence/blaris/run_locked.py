"""Prepare unlocked, then use the standard worker and trace under OVH-BENCH."""

import argparse
import json
import math
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import time

from admission import admits, edge, load_exceeds

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "harness"))
from native_execution import NativeExecution, digest, execute, samples
from axis_planner import plan_adapter, work_directory


BYTES = 10_192_446
SHA = "b24c37886142e11d0ee687db6ab06f936207aa7f2ea1fd1d9a36763c7a507e6a"
AXES = ("ratio", "decode", "region", "break_even")
ADAPTERS = ("zstd_seekable", "lzhb", "blaris")
REFERENCE = {
    "zstd_seekable": "ef1332f99ce4a416a19bd8c5243ca5e3b56872545fda51424c9976f352213c50",
    "lzhb": "de9d8e119d860558ec5b3c191ec363194141d7e28f2266cb924d5eb94a36faa2",
}
WARMUP = """
    struct timespec begin, tick;
    if(clock_gettime(CLOCK_PROCESS_CPUTIME_ID,&begin)) die("warmup clock");
    const uint64_t warm_offset=region?(fn-length)/2:0;
    do {
        int64_t n=region?read_region(ctx,warm_offset,out,length):decode(ctx,out,length);
        if(n!=(int64_t)length || memcmp(out,original+warm_offset,length)) die("warmup decoded bytes differ");
        if(clock_gettime(CLOCK_PROCESS_CPUTIME_ID,&tick)) die("warmup clock");
    } while((tick.tv_sec-begin.tv_sec)*1e9+tick.tv_nsec-begin.tv_nsec<250000000);
"""


def store(path, value):
    path.write_text(json.dumps(value, indent=2, default=str) + "\n")


def compile_worker(out):
    source = ROOT / "harness/native_measure.c"
    worker = out / "native-measure"
    copy = out / "native_measure_warm.c"
    text = source.read_text()
    marker = "    uint64_t seed=20260909;"
    if text.count(marker) != 1:
        raise ValueError("native worker warmup insertion point changed")
    copy.write_text(text.replace(marker, WARMUP + marker))
    cmd = ["gcc", "-O3", "-std=gnu11", "-Wall", "-Wextra", "-Werror", "-I", str(ROOT / "harness"),
           str(copy), "-ldl", "-o", str(worker)]
    subprocess.run(cmd, check=True)
    return worker, {"command": cmd, "source_sha256": digest(source), "warm_source_sha256": digest(copy),
                    "worker_sha256": digest(worker), "compiler": subprocess.check_output(["gcc", "--version"], text=True).splitlines()[0]}


def prepare(out, original):
    if original.stat().st_size != BYTES or digest(original) != SHA:
        raise ValueError("dickens archive member differs")
    out.mkdir()
    worker, build = compile_worker(out)
    runner = NativeExecution(worker, original, out, copies=(1,))
    base = ROOT / ".work/adapter-check"
    codecs = {}
    for label in ADAPTERS:
        adapter = ROOT / "codecs" / (label + ".sh")
        plan = plan_adapter(adapter, work_directory(adapter, base), AXES)
        state = runner.prepare(plan)
        ratio = runner.ratio(plan)
        if label in REFERENCE and digest(state["archive"]) != REFERENCE[label]:
            raise ValueError(f"{label}: ENC-RA-1 archive digest differs")
        codecs[label] = {"plan": plan, "state": state, "ratio": ratio}
    store(out / "prepared.json", {"worker": worker, "build": build, "input": original, "corpus_sha256": SHA, "codecs": codecs})


def observed_edge():
    state = edge()
    frequency = Path("/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq")
    if frequency.is_file():
        state["cpu0_boundary_khz"] = int(frequency.read_text().strip())
    return state


def observe(out, runner, item, phase, label):
    plan, state = item["plan"], item["state"]
    path = out / (label + ".jsonl")
    command = [str(runner.worker), state["library"], state["archive"], str(runner.original), phase, state["sidecar"]]
    start = observed_edge()
    if load_exceeds(start):
        store(path.with_suffix(".json"), {"status": "LOADED", "start": start})
        raise RuntimeError("LOADED")
    started = time.monotonic_ns()
    with path.open("w") as stdout, path.with_suffix(".stderr").open("w") as stderr:
        execute(command, stdout=stdout, stderr=stderr, timeout=900, env=runner.environment(plan))
    duration = time.monotonic_ns() - started
    receipt = {"start": start, "end": observed_edge(), "duration_ns": duration, "command": command,
               "samples_sha256": digest(path)}
    status = "CLEAN" if admits(receipt) else "LOADED"
    store(path.with_suffix(".json"), {"status": status, **receipt})
    if status != "CLEAN":
        raise RuntimeError(status)
    data = samples(path, phase, BYTES)
    if phase == "region":
        ordered = sorted(row["latency_ms"] for row in data)
        return {f"p{p}_ms": ordered[math.ceil(p / 100 * len(ordered)) - 1] for p in (50, 99)}
    return {"decode_ms": median(row["wall_ms"] for row in data)}


def measure(out, attempt):
    if os.sched_getaffinity(0) != {0}:
        raise ValueError("benchmark must be pinned to CPU0")
    prepared = json.loads((out / "prepared.json").read_bytes())
    runner = NativeExecution(prepared["worker"], prepared["input"], out)
    if digest(runner.original) != SHA or digest(runner.worker) != prepared["build"]["worker_sha256"]:
        raise ValueError("prepared worker or input changed")
    codecs = prepared["codecs"]
    for item in codecs.values():
        plan = item["plan"]
        if plan_adapter(plan["adapter"], plan["work"], AXES) != plan:
            raise ValueError("qualification drifted")
        if any(digest(path) != value["sha256"] for path, value in item["state"]["artifacts"].items()):
            raise ValueError("archive drifted")
    attempt.mkdir()
    baseline = codecs["zstd_seekable"]
    aa_region = [observe(attempt, runner, baseline, "region", f"aa-{i}-region") for i in (1, 2)]
    aa_decode = [observe(attempt, runner, baseline, "decode", f"aa-{i}-decode") for i in (1, 2)]
    r = [row["p50_ms"] for row in aa_region]
    d = [row["decode_ms"] for row in aa_decode]
    spread = {"p50": max(r) / min(r) - 1, "decode": max(d) / min(d) - 1}
    store(attempt / "aa.json", {"region": aa_region, "decode": aa_decode, "spread": spread})
    if max(spread.values()) >= 0.05:
        raise ValueError(f"A/A exceeds 5%: {spread}")
    result = {key: {"archive_bytes": item["ratio"]["archive_bytes"]} for key, item in codecs.items()}
    for phase, order in (("decode", ADAPTERS), ("region", ADAPTERS[::-1])):
        for key in order:
            result[key].update(observe(attempt, runner, codecs[key], phase, f"{key}-{phase}"))
    for row in result.values():
        row["decode_MB_s"] = BYTES / 1000 / row["decode_ms"]
        row["break_even"] = math.floor(row["decode_ms"] / row["p50_ms"]) + 1
    store(attempt / "result.json", result)
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("prepare", "measure"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("input_or_attempt", type=Path)
    args = parser.parse_args()
    try:
        (prepare if args.phase == "prepare" else measure)(args.directory.resolve(), args.input_or_attempt.resolve())
    except RuntimeError as error:
        if str(error) == "LOADED":
            sys.exit(75)
        raise
