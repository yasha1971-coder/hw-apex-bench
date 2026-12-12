#!/usr/bin/env python3
"""Run lzbench CPU measurements and prepare a checked publication bundle."""

import argparse
import csv
import gzip
from hashlib import file_digest
import json
from math import isfinite
import os
from pathlib import Path
import platform
import shlex
from shutil import copyfile, copyfileobj
from statistics import median
import subprocess
import tempfile
import traceback


SOURCE = "https://github.com/inikep/lzbench.git"
PIN = "5506d5c8420b65042f3ccb7edc895b4329fb9bb4"
CORPUS = "https://raw.githubusercontent.com/DataCompression/corpus-collection/main/Silesia-Corpus/silesia.tar.gz"
GZIP_SHA = "4eedfb1a11acf1f5c63abc2845bd6c043b1ca75d11b199f9f8c719e30f132de8"
TAR_SHA = "a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2"
TAR_SIZE = 211947520
ROSTER = {
    "aceapex_fast,1": "aceapex 2.6.6 fast -1",
    "aceapex_fast,3": "aceapex 2.6.6 fast -3",
    "aceapex,1": "aceapex 2.6.6 -1",
    "aceapex,3": "aceapex 2.6.6 -3",
    "misa77,1": "misa77 0.9.0 -1",
    "misa77,3": "misa77 0.9.0 -3",
    "zstd,1": "zstd 1.6.0 -1",
    "zstd,3": "zstd 1.6.0 -3",
    "lz4": "lz4 1.11.0",
}
TIME = ("Compression time in us", "Decompression time in us")
SPEED = ("Compression speed", "Decompression speed")


def sha(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def run(argv, log, *, output=None, timeout=360):
    argv = [str(arg) for arg in argv]
    print("+", shlex.join(argv), file=log, flush=True)
    if output is None:
        subprocess.run(argv, check=True, stdout=log, stderr=log, timeout=timeout)
    else:
        with output.open("x") as stream:
            subprocess.run(argv, check=True, stdout=stream, stderr=log, timeout=timeout)


def verified_rows(path, expected, size, columns):
    with path.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    names = [row["Compressor name"] for row in rows]
    if len(names) != len(expected) or set(names) != set(expected):
        raise ValueError(f"{path.name}: incomplete codec roster")
    for row in rows:
        times = [float(row[column]) for column in columns]
        if (int(row["Original size"]) != size or int(row["Compressed size"]) <= 0 or
                any(not isfinite(value) or value <= 0 for value in times)):
            raise ValueError(f"{path.name}: invalid bytes or timing")
    return {row["Compressor name"]: row for row in rows}


def build(work, out, log):
    src = work / "lzbench"
    run(["git", "init", "-q", src], log)
    run(["git", "-C", src, "-c", "credential.helper=", "fetch", "-q", "--depth=1", SOURCE, PIN], log)
    run(["git", "-C", src, "checkout", "-q", "--detach", "FETCH_HEAD"], log)
    if subprocess.check_output(["git", "-C", src, "rev-parse", "HEAD"], text=True).strip() != PIN:
        raise ValueError("lzbench source pin differs")
    run(["git", "-C", src, "status", "--porcelain"], log, output=out / "source-status.txt")
    if (out / "source-status.txt").read_text().strip():
        raise ValueError("lzbench checkout is dirty")
    run(["make", "-C", src, "-j2", "CC=gcc", "CXX=g++", "BUILD_ONLY=ACEAPEX MISA77 ZSTD LZ4"], log)
    run(["git", "-C", src, "diff", "--quiet", "HEAD"], log)
    exe = src / "lzbench"
    (out / "binary.sha256").write_text(f"{sha(exe)}  lzbench\n")
    (out / "source.sha").write_text(f"{PIN}\n")
    run([exe, "-V"], log, output=out / "version.txt")
    run([exe, "-l"], log, output=out / "codecs.txt")
    return exe


def corpus(work, log):
    compressed = work / "silesia.tar.gz"
    original = work / "silesia.ref.tar"
    run(["curl", "--fail", "--silent", "--show-error", "--location", "--proto", "=https",
         "--retry", "2", "--max-time", "180", "--output", compressed, CORPUS], log)
    if sha(compressed) != GZIP_SHA:
        raise ValueError("Silesia gzip SHA-256 differs")
    with gzip.open(compressed, "rb") as stream, original.open("xb") as out:
        copyfileobj(stream, out)
    if original.stat().st_size != TAR_SIZE or sha(original) != TAR_SHA:
        raise ValueError("Silesia TAR length or SHA-256 differs")
    return original


def bench(exe, cpu, selection, original, path, log, *, smoke=False, warm=False):
    timings = ["-t0,0", "-i1,1"] if smoke else ["-t1,1", "-i1,1" if warm else "-i3,3", "-z"]
    run(["taskset", "-c", cpu, exe, "-x", "-I1", "-T1", "-b0", "-p3", "-o4",
         *timings, "-e" + selection, original], log, output=path, timeout=180)
    expected = [ROSTER[name] for name in selection.split("/")]
    return verified_rows(path, expected, original.stat().st_size, SPEED if smoke else TIME)


def series(exe, cpu, original, out, log):
    def observe(codec, label):
        bench(exe, cpu, codec, original, out / f"{label}.warm.csv", log, warm=True)
        return bench(exe, cpu, codec, original, out / f"{label}.csv", log)[ROSTER[codec]]

    aa = [observe("zstd,1", f"aa-{i}") for i in range(2)]
    if len({row["Compressed size"] for row in aa}) != 1:
        raise ValueError("A/A archive size drift")
    for column in TIME:
        a, b = [int(row[column]) for row in aa]
        if max(a, b) * 100 >= min(a, b) * 105:
            raise ValueError(f"A/A spread at least 5%: {column}")

    names = list(ROSTER)
    collected = {key: [] for key in names}
    for rotation, shift in enumerate((0, 3, 6), 1):
        order = names[shift:] + names[:shift]
        (out / f"round-{rotation}.order").write_text("\n".join(order) + "\n")
        for codec in order:
            collected[codec].append(observe(codec, f"round-{rotation}-{names.index(codec):02d}"))

    output = []
    for key, rows in collected.items():
        sizes = {int(row["Compressed size"]) for row in rows}
        if len(sizes) != 1:
            raise ValueError(f"{key}: compressed size drift")
        output.append([ROSTER[key], TAR_SIZE, sizes.pop(), *(median(int(row[col]) for row in rows) for col in TIME)])
    if sha(original) != TAR_SHA:
        raise ValueError("input changed during the timed series")
    with (out / "median.csv").open("x", newline="") as stream:
        csv_out = csv.writer(stream)
        csv_out.writerow(("codec", "original_bytes", "compressed_bytes", "median_compression_us", "median_decompression_us"))
        csv_out.writerows(output)


def prepare_publication(out, cpu):
    public = out / "public"
    public.mkdir()
    data_files = [out / name for name in ("median.csv", "binary.sha256", "corpus.sha256", "source.sha")]
    data_files.extend(path for pattern in ("aa-*.csv", "round-*.csv", "round-*.order") for path in out.glob(pattern))
    for path in data_files:
        copyfile(path, public / path.name)

    cpu_info = Path("/proc/cpuinfo").read_text().splitlines()
    model = next((line.split(":", 1)[1].strip() for line in cpu_info if line.startswith("model name")), platform.machine())
    host = {"cpu_model": model, "vcpu": cpu, "kernel": platform.release(),
            "compiler": subprocess.check_output(["gcc", "--version"], text=True).splitlines()[0],
            "runner_image": os.getenv("ImageVersion"), "workflow_commit": os.getenv("GITHUB_SHA")}
    (public / "host.json").write_text(json.dumps(host, indent=2) + "\n")

    lines = ["# BENCH-AUTO-1 CPU on Silesia", "",
             "One pinned vCPU, whole-file in-memory lzbench. Medians of three rounds.", "",
             "| Codec | Compressed bytes | Stored / input | C (MB/s) | D (MB/s) |",
             "| --- | ---: | ---: | ---: | ---: |"]
    with (public / "median.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            original, stored = (int(row[key]) for key in ("original_bytes", "compressed_bytes"))
            c, d = (original / int(row[f"median_{phase}_us"]) for phase in ("compression", "decompression"))
            lines.append(f"| {row['codec']} | {stored} | {stored / original:.2%} | {c:.2f} | {d:.2f} |")
    (public / "TABLE.md").write_text("\n".join(lines) + "\n")
    (public / "SHA256SUMS").write_text("".join(f"{sha(path)}  {path.name}\n" for path in sorted(public.iterdir())))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("smoke", "silesia"), default="smoke")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    os.environ.update(LC_ALL="C", GIT_TERMINAL_PROMPT="0")
    out = args.out.resolve()
    out.mkdir()
    cpu = min(os.sched_getaffinity(0))
    try:
        with tempfile.TemporaryDirectory(prefix="bench-auto-cpu-") as temp, (out / "run.log").open("x") as log:
            work = Path(temp)
            print(f"mode={args.mode} cpu={cpu} run_id={os.getenv('GITHUB_RUN_ID', 'local')}", file=log, flush=True)
            for command in (["date", "-u"], ["uname", "-a"], ["lscpu"], ["gcc", "--version"], ["g++", "--version"]):
                run(command, log)
            exe = build(work, out, log)
            smoke = work / "smoke.bin"
            smoke.write_bytes(bytes(range(256)) * 16)
            bench(exe, cpu, "/".join(ROSTER), smoke, out / "smoke.csv", log, smoke=True)
            if args.mode == "silesia":
                original = corpus(work, log)
                (out / "corpus.sha256").write_text(f"{TAR_SHA}  silesia.ref.tar\n")
                series(exe, cpu, original, out, log)
                prepare_publication(out, cpu)
    except Exception:
        with (out / "run.log").open("a") as log:
            traceback.print_exc(file=log)
        (out / "status").write_text("FAIL\n")
        print("BENCH-AUTO-1 failed before completing the requested scope.")
        return 1
    (out / "status").write_text("PASS\n")
    files = sorted(path for path in out.iterdir() if path.is_file())
    (out / "evidence.sha256").write_text("".join(f"{sha(path)}  {path.name}\n" for path in files))
    print(f"BENCH-AUTO-1 {args.mode} passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
