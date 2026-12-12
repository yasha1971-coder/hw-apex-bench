#!/usr/bin/env python3
import argparse
import hashlib
import io
import json
import random
from pathlib import Path
from statistics import median
import subprocess
from time import monotonic_ns, perf_counter_ns

import rapidgzip


CHR1_SHA = "04ee6db2e94ccc4daddc168453189d8c17a01454ba67ac0443a73a0401408ee0"
G = 16_384
READ = 4096
CHUNKS = (256 * 1024, 4 * 1024 * 1024)
BASELINES = {"aceapex": ("ace", None), "aceapex-interactive": ("interactive", None),
             "bgzf": ("bgzf", "bgzf.gzi")}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def file_info(path):
    with path.open("rb") as stream:
        return {"bytes": path.stat().st_size, "sha256": hashlib.file_digest(stream, "sha256").hexdigest()}


def gzip_reader(source, chunk):
    if isinstance(source, bytes):
        return rapidgzip.RapidgzipFile(io.BytesIO(source), parallelization=1, chunk_size=chunk,
                                       io_read_method=rapidgzip.IOReadMethod.LOCKED_READ_AND_SEEK)
    return rapidgzip.RapidgzipFile(str(source), parallelization=1, chunk_size=chunk)


def index_path(work, chunk):
    return work / f"{chunk}.gztool"


def build_indexes(work, archive, size):
    indexes = {}
    for chunk in CHUNKS:
        index = index_path(work, chunk)
        default = index.with_suffix(".indexed-gzip")
        with gzip_reader(archive, chunk) as reader:
            points = sorted(reader.block_offsets().items())
            require(reader.block_offsets_complete() and points[-1][1] == size, "incomplete index")
            reader.export_index(str(index), index_format=rapidgzip.IndexFormat.GZTOOL)
            reader.export_index(str(default))
        with gzip_reader(archive, chunk) as reader:
            reader.import_index(str(index))
            imported = sorted(reader.block_offsets().items())
            require(imported == points, "imported seek points differ")
            restored = hashlib.file_digest(reader, "sha256").hexdigest()
            require(restored == CHR1_SHA, "indexed gzip restoration differs")
        indexes[str(chunk)] = {"gztool": file_info(index), "indexed_gzip": file_info(default),
                               "points_compressed_bits_raw_bytes": points}
    return indexes


def read_trace(reader, original, offsets, timed):
    times = []
    for offset in offsets:
        start = perf_counter_ns() if timed else 0
        reader.seek(offset)
        restored = reader.read(READ)
        if timed:
            times.append(perf_counter_ns() - start)
        require(restored == original[offset:offset + READ], f"gzip read differs at {offset}")
    return times


def time_gzip(source, chunk, index, original, offsets, warm):
    with gzip_reader(source, chunk) as reader:
        stream = io.BytesIO(index)
        start = perf_counter_ns()
        reader.import_index(stream)
        import_ns = perf_counter_ns() - start
        require(reader.block_offsets_complete(), "index import did not complete")
        deadline = monotonic_ns() + 250_000_000
        while monotonic_ns() < deadline:
            read_trace(reader, original, warm, timed=False)
        return read_trace(reader, original, offsets, timed=True), import_ns


def main():
    parser = argparse.ArgumentParser(description="Measure indexed reads from one chr1 gzip member")
    parser.add_argument("mode", choices=("prepare", "time"))
    parser.add_argument("raw", type=Path)
    parser.add_argument("region_work", type=Path, help="prepared REGION-CHECK directory")
    parser.add_argument("work", type=Path, help="dedicated output directory")
    args = parser.parse_args()
    require(rapidgzip.__version__ == "0.16.2", "rapidgzip must be 0.16.2")
    args.work.mkdir(parents=True, exist_ok=True)
    archive = args.work / "chr1.gz"
    manifest_path = args.work / "manifest.json"
    original = args.raw.read_bytes()
    require(hashlib.sha256(original).hexdigest() == CHR1_SHA, "wrong chr1")
    trace = args.work / "offsets.txt"
    random_offsets = random.Random(0xCABE2026)
    limit = len(original) - READ
    offsets = [0, 4094, G - 2, 65534, limit]
    offsets += [random_offsets.randrange(limit + 1) for _ in range(1000 - len(offsets))]
    warm = [random_offsets.randrange(limit + 1) for _ in range(16)]
    region = args.region_work / "chr1-16384"
    binary = args.region_work / "bin/region-time"

    def baseline_command(codec, mode):
        data, index = BASELINES[codec]
        return [str(binary), str(args.raw), codec, str(region / data), str(region / index) if index else "-",
                str(G), str(READ), str(trace), mode, "1"]

    if args.mode == "prepare":
        trace.write_text("".join(f"{offset}\n" for offset in offsets), encoding="ascii")
        with archive.open("wb") as stream:
            subprocess.run(["gzip", "-n", "-6", "-c", str(args.raw)], stdout=stream, check=True)
        for codec in BASELINES:
            subprocess.run(baseline_command(codec, "check"), check=True)
        manifest = {"raw": file_info(args.raw), "gzip": file_info(archive), "offsets": file_info(trace),
                    "region_time": file_info(binary), "rapidgzip": rapidgzip.__version__,
                    "gnu_gzip": subprocess.check_output(["gzip", "--version"], text=True).splitlines()[0],
                    "baselines": {codec: {"archive": file_info(region / data),
                                           "index": file_info(region / index) if index else None}
                                  for codec, (data, index) in BASELINES.items()},
                    "indexes": build_indexes(args.work, archive, len(original))}
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        return

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    require(file_info(trace) == manifest["offsets"], "trace changed after preparation")
    resident_archive = archive.read_bytes()
    indexes = {chunk: index_path(args.work, chunk).read_bytes() for chunk in CHUNKS}
    cases = {f"{chunk}-{mode}": (chunk, source) for chunk in CHUNKS
             for mode, source in (("bytesio", resident_archive), ("pread", archive))}
    cases[f"{CHUNKS[0]}-aa"] = cases[f"{CHUNKS[0]}-bytesio"]
    names = list(cases) + list(BASELINES)
    measurements = []
    for round_number in range(5):
        for name in names[round_number:] + names[:round_number]:
            if name in BASELINES:
                values = subprocess.check_output(baseline_command(name, "time"), text=True)
                times, import_ns = [int(value) for value in values.split()], None
            else:
                chunk, source = cases[name]
                times, import_ns = time_gzip(source, chunk, indexes[chunk], original, offsets, warm)
            require(len(times) == len(offsets) and min(times) > 0, "missing or invalid timing sample")
            measurements.append({"round": round_number + 1, "reader": name, "index_import_ns": import_ns,
                                 "request_ns": times})
            print(f"round {round_number + 1}: {name}", flush=True)
    p50_by_name = {name: median(median(row["request_ns"]) for row in measurements if row["reader"] == name)
                   for name in cases}
    left, right = (p50_by_name[f"{CHUNKS[0]}-{name}"] for name in ("bytesio", "aa"))
    aa_gap = abs(left - right) / ((left + right) / 2)
    output = args.work / "timings.json"
    require(not output.exists(), "previous timing evidence exists")
    output.write_text(json.dumps({"aa_p50_gap": aa_gap, "measurements": measurements}) + "\n", encoding="utf-8")
    if aa_gap > 0.05:
        raise SystemExit(76)


if __name__ == "__main__":
    main()
