#!/usr/bin/env python3
"""CPU trunk-gpu measurements from the same immutable compressed archive per codec."""

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import statistics as stat
import subprocess
import time


CODECS = ("aceapex", "bgzf", "zstd")
ORDER = "ABBAAB"
OFFSETS = 1000
MASK64 = (1 << 64) - 1


def sha(path):
    with path.open("rb") as handle:
        value = hashlib.sha256()
        for data in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            value.update(data)
    return value.hexdigest()


def run(command, capture=False, cpus=None):
    return subprocess.run([str(x) for x in command], check=True, text=True,
                          stdout=subprocess.PIPE if capture else None,
                          preexec_fn=None if cpus is None else lambda: os.sched_setaffinity(0, cpus)).stdout


def requests(size, length):
    if size < length:
        raise ValueError("corpus smaller than section length")
    return [0, size - length] + [((i * 11400714819323198485 + 20261218) & MASK64) % (size - length + 1)
                                 for i in range(2, OFFSETS)]


def execution_env():
    return {key: value for key, value in os.environ.items()
            if not key.startswith(("AX_", "ACEAPEX_", "LIT_CHUNK", "FSE_CHUNK"))}


def paths(work):
    return {"aceapex": (work / "input.aet", None),
            "bgzf": (work / "input.bgz", work / "input.bgz.gzi"),
            "zstd": (work / "input.zst", None)}


def archive_info(archive, index):
    result = {"archive_bytes": archive.stat().st_size, "archive_sha256": sha(archive),
              "index_bytes": index.stat().st_size if index else 0,
              "index_sha256": sha(index) if index else None}
    if archive.suffix == ".aet":
        with archive.open("rb") as handle:
            header = handle.read(28)
        version = int.from_bytes(header[8:12], "little")
        if version != 2:
            raise RuntimeError(f"expected v2 ACEAPEX archive, got {version}")
        result.update(format_version=version, block_bytes=int.from_bytes(header[20:24], "little"),
                      blocks=int.from_bytes(header[24:28], "little"))
    return result


def prepare(args, archives):
    ace, _ = archives["aceapex"]
    if args.ace_archive:
        if ace.resolve() != args.ace_archive.resolve():
            raise ValueError("supply exact ACE archive as work/input.aet; use a symlink if external")
    elif not ace.is_file():
        ra = ["--ra"] if args.ace_ra else []
        subprocess.run([str(args.build / "bin/aceapex"), "c", *ra, "--level", "12", "--threads", "1",
                        "--in", str(args.input), "--out", str(ace)], check=True, env=execution_env())
    if args.ace_ra:
        return {"aceapex": archive_info(*archives["aceapex"])}
    bgzf, index = archives["bgzf"]
    zstd, _ = archives["zstd"]
    if not bgzf.is_file() and not index.is_file():
        with bgzf.open("xb") as stream:
            subprocess.run([str(args.build / "bin/bgzip"), "-l", "3", "-@", "1", "-c", "-i", "-I", str(index), str(args.input)],
                           stdout=stream, check=True)
    if not zstd.is_file():
        run([args.build / "bin/cpu_bench", "encode-zstd", args.input, zstd])
    return {codec: archive_info(*archives[codec]) for codec in CODECS}


def gap(values):
    a = stat.median([value for arm, value in zip(ORDER, values) if arm == "A"])
    b = stat.median([value for arm, value in zip(ORDER, values) if arm == "B"])
    return 100 * abs(a - b) / min(a, b) if min(a, b) > 0 else math.inf


def capacity():
    cpus = sorted(os.sched_getaffinity(0))
    quota_path = Path("/sys/fs/cgroup/cpu.max")
    if quota_path.exists():
        quota, period = quota_path.read_text().split()
        available = len(cpus) if quota == "max" else min(len(cpus), int(quota) // int(period))
    else:
        available = len(cpus)
    return cpus, available


def section_sha(raw, offsets, length):
    digest = hashlib.sha256()
    with raw.open("rb") as stream:
        for offset in offsets:
            stream.seek(offset)
            block = stream.read(length)
            if len(block) != length:
                raise RuntimeError("reference read short")
            digest.update(block)
    return digest.hexdigest()


def load_state():
    def process_times():
        values = {}
        for entry in Path("/proc").iterdir():
            if not entry.name.isdecimal() or int(entry.name) == os.getpid():
                continue
            try:
                record = (entry / "stat").read_text()
                split = record.rfind(")")
                fields = record[split + 2:].split()
                values[entry.name] = (record[record.find("(") + 1:split], int(fields[19]), int(fields[11]) + int(fields[12]))
            except (OSError, ValueError, IndexError):
                continue
        return values

    start = time.monotonic()
    first = process_times()
    time.sleep(.25)
    second = process_times()
    elapsed = time.monotonic() - start
    tasks = []
    for pid, (comm, start_ticks, total) in second.items():
        if pid in first and first[pid][1] == start_ticks:
            cpu = (total - first[pid][2]) * 100 / (os.sysconf("SC_CLK_TCK") * elapsed)
            if cpu > 10:
                tasks.append({"pid": pid, "comm": comm, "cpu_percent": cpu})
    governors = {}
    for cpu in sorted(os.sched_getaffinity(0)):
        path = Path(f"/sys/devices/system/cpu/cpu{cpu}/cpufreq/scaling_governor")
        try:
            governors[str(cpu)] = path.read_text().strip()
        except OSError:
            governors[str(cpu)] = "unavailable"
    return {"utc": subprocess.check_output(["date", "-u", "+%Y-%m-%dT%H:%M:%SZ"], text=True).strip(),
            "loadavg": Path("/proc/loadavg").read_text().strip(), "nproc": os.cpu_count(),
            "kernel": subprocess.check_output(["uname", "-sr"], text=True).strip(),
            "governors": governors,
            "top": subprocess.check_output(["ps", "-eo", "pid,user,pcpu,comm", "--sort=-pcpu"], text=True).splitlines()[:8],
            "concurrent_cpu_gt10": tasks}


def emit(stream, row):
    stream.write(json.dumps(row) + "\n")
    stream.flush()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--ace-archive", type=Path)
    parser.add_argument("--ace-ra", action="store_true", help="measure only ACEAPEX level 12 --ra (v2, 64 KiB blocks)")
    parser.add_argument("--threads", choices=("1", "1,16"), default="1,16",
                        help="full-decode worker counts; use 1 on runners with fewer than 16 logical CPUs")
    parser.add_argument("--only", action="append", default=[], metavar="TYPE:CODEC:SIZE",
                        help="repeat only explicitly selected cells, e.g. full:aceapex:1 or section:zstd:4096")
    stage = parser.add_mutually_exclusive_group(required=True)
    stage.add_argument("--prepare-only", action="store_true")
    stage.add_argument("--check-only", action="store_true")
    stage.add_argument("--measure", action="store_true")
    args = parser.parse_args()
    if args.measure and os.environ.get("HW_TRUNK_LOCKED") != "1":
        parser.error("--measure requires shared benchmark lock (HW_TRUNK_LOCKED=1)")
    args.work.mkdir(parents=True, exist_ok=True)
    if sha(args.input) != args.sha256:
        raise ValueError("input SHA does not match registered corpus")
    raw_bytes = args.input.stat().st_size
    codecs = ("aceapex",) if args.ace_ra else CODECS
    all_archives = {codec: pair for codec, pair in paths(args.work).items() if codec in codecs}
    if not args.prepare_only and any(not file.is_file() for pair in all_archives.values() for file in pair if file):
        raise RuntimeError("archive preparation not complete")
    info = prepare(args, all_archives) if args.prepare_only else {codec: archive_info(*all_archives[codec]) for codec in codecs}
    if args.ace_ra:
        archive = info["aceapex"]
        if archive["block_bytes"] != 65536 or archive["blocks"] != (raw_bytes + 65535) // 65536:
            raise RuntimeError("expected --ra v2 archive with exactly 64 KiB blocks")
    cpus, cpu_capacity = capacity()
    requested_threads = [int(value) for value in args.threads.split(",")]
    all_cells = {f"full:{codec}:{count}" for codec in codecs for count in requested_threads if count <= cpu_capacity}
    all_cells.update(f"section:{codec}:{width}" for codec in codecs for width in (4096, 65536))
    selected = set(args.only) if args.only else all_cells
    if not selected <= all_cells or len(set(args.only)) != len(args.only):
        parser.error("--only contains an unavailable or repeated cell")
    if args.measure and max(requested_threads) > cpu_capacity:
        raise RuntimeError("requested worker count exceeds available logical CPUs")
    mode = "time" if args.measure else "check"
    output = args.work / "temporary-restored"
    with args.output.open("x", encoding="utf-8") as receipt:
        emit(receipt, {"type": "passport", "input_bytes": raw_bytes, "input_sha256": args.sha256,
                       "stage": "prepare" if args.prepare_only else mode, "available_cpus": cpus,
                       "cpu_capacity": cpu_capacity, "requested_threads": requested_threads,
                       "selected_cells": sorted(selected),
                       "unsupported_full_t16": cpu_capacity < 16,
                       "harness_source_sha256": {name: sha(Path(__file__).with_name(name)) for name in ("cpu.py", "cpu_bench.cpp", "build_cpu.sh")},
                       "build": (args.build / "build-passport.txt").read_text().splitlines(),
                       "host": subprocess.check_output(["lscpu"], text=True).splitlines(), "begin": load_state(),
                       "archive_metadata": info, "config": {"aceapex": ("default level 12 --ra, 64 KiB blocks, 1 writer thread"
                                                                      if args.ace_ra else "default level 12, 1 writer thread"),
                         "bgzf": "HTSlib level 3 default members + .gzi, 1 writer thread",
                         "zstd": "Zstd level 3, 64 KiB frames, seek-table checksums, 1 writer thread",
                         "full": "RAM archive, decoder setup and integrity included; SHA and comparison outside timer; zstd independent parallel frame dispatch",
                         "section": "single-thread persistent readers, RAM, same 1000 offsets for all readers, logical bytes checked"}})
        if args.prepare_only:
            return
        for codec in codecs:
            archive, index = all_archives[codec]
            for threads in [count for count in requested_threads if count <= cpu_capacity]:
                if f"full:{codec}:{threads}" not in selected:
                    continue
                before = load_state()
                measured = run([args.build / "bin/cpu_bench", "full", codec, args.input, archive,
                                threads, output, mode], capture=True, cpus=cpus[:threads])
                output_sha = sha(output)
                if output_sha != args.sha256:
                    raise RuntimeError("full SHA mismatch")
                output.unlink()
                item = {"type": "full", "codec": codec, "threads": threads, "pinned_cpus": cpus[:threads], "output_sha256": output_sha,
                        "begin": before, "end": load_state(), "archive_sha256": info[codec]["archive_sha256"]}
                if args.measure:
                    samples = [[int(field) for field in line.split()] for line in measured.splitlines()]
                    if len(samples) != len(ORDER) or any(len(row) != 2 or row[0] < 1000000000 or row[1] < 1 for row in samples):
                        raise RuntimeError("incomplete full samples")
                    means = [elapsed / count for elapsed, count in samples]
                    aa = gap(means)
                    load_ok = not (item["begin"]["concurrent_cpu_gt10"] or item["end"]["concurrent_cpu_gt10"])
                    item.update(order=ORDER, samples=samples, aa_percent=aa, aa_limit=2 if threads == 1 else 5,
                                aa_pass=aa <= (2 if threads == 1 else 5), load_pass=load_ok,
                                median_decode_ns=stat.median(means))
                emit(receipt, item)
            for size in (4096, 65536):
                if f"section:{codec}:{size}" not in selected:
                    continue
                offsets = requests(raw_bytes, size)
                trace = args.work / f"offsets-{size}.txt"
                trace.write_text("\n".join(str(offset) for offset in offsets) + "\n", encoding="ascii")
                expected_sha = section_sha(args.input, offsets, size)
                before = load_state()
                measured = run([args.build / "bin/cpu_bench", "section", codec, args.input, archive,
                                index or "-", size, trace, output, mode], capture=True, cpus=cpus[:1])
                actual_sha = sha(output)
                if actual_sha != expected_sha:
                    raise RuntimeError("region SHA mismatch")
                output.unlink()
                item = {"type": "section", "codec": codec, "length": size, "pinned_cpus": cpus[:1], "output_sha256": actual_sha,
                        "trace_sha256": sha(trace), "requests": len(offsets), "begin": before, "end": load_state(),
                        "archive_sha256": info[codec]["archive_sha256"]}
                if args.measure:
                    samples = [[int(field) for field in line.split()] for line in measured.splitlines()]
                    if len(samples) != len(ORDER) or any(len(row) != OFFSETS for row in samples):
                        raise RuntimeError("incomplete section samples")
                    p50 = [stat.median(row) for row in samples]
                    p99 = [sorted(row)[math.ceil(.99 * len(row)) - 1] for row in samples]
                    aa50, aa99 = gap(p50), gap(p99)
                    load_ok = not (item["begin"]["concurrent_cpu_gt10"] or item["end"]["concurrent_cpu_gt10"])
                    item.update(order=ORDER, samples_ns=samples, aa_p50_percent=aa50, aa_p99_percent=aa99,
                                aa_limit=2, aa_p50_pass=aa50 <= 2, aa_p99_pass=aa99 <= 2,
                                load_pass=load_ok, p50_ns=stat.median(p50), p99_ns=stat.median(p99))
                emit(receipt, item)
        if info != {codec: archive_info(*all_archives[codec]) for codec in codecs}:
            raise RuntimeError("archive changed during replay")
        emit(receipt, {"type": "complete", "end": load_state()})


if __name__ == "__main__":
    main()
