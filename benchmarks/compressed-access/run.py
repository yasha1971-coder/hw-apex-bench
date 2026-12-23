"""Screen and measure three compressed-access workloads with exact controls."""

import argparse
import gzip
import hashlib
import json
import math
import os
import platform
import random
import statistics
import struct
import subprocess
import sys
import time
from pathlib import Path

import rapidgzip

from region import GRANULARITIES, cell as region_cell, offsets as region_offsets
from report import AA_ATTEMPTS, AA_LIMIT
from search import Search, benchmark as search_benchmark, input_identity as search_identity


MEDIAN = statistics.median
WORKERS = (1, 2, 4)
SCREEN = 0.15
BATCH = 0.25
AXES = ("region", "parallel", "search")


def enabled_axes():
    flags = {"parallel": "COMPRESSED_ACCESS_PARALLEL", "region": "COMPRESSED_ACCESS_REGION"}
    return tuple(axis for axis in AXES if axis not in flags or os.environ.get(flags[axis]) == "true")


def run(command, *, output=None, env=None):
    options = dict(check=True, env=env)
    if isinstance(output, Path):
        with output.open("wb") as handle:
            subprocess.run(command, stdout=handle, **options)
    else:
        return subprocess.run(command, stdout=output, **options).stdout


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fixture(path, mib):
    rng = random.Random(702)
    blocks = []
    for i in range(mib * 16):
        text = b"".join(
            f"record {j % 932:03d} segment {i % 27:02d} value={rng.randrange(32768):05d}\n".encode()
            for j in range(1250)
        )
        blocks.append((text + rng.randbytes(65536))[:65536])
    raw = b"".join(blocks)
    path.write_bytes(raw)
    return raw


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def gzip_archive(source, target):
    with source.open("rb") as raw, target.open("wb") as compressed:
        with gzip.GzipFile(filename="", mode="wb", fileobj=compressed, mtime=0, compresslevel=3) as stream:
            while chunk := raw.read(1 << 20):
                stream.write(chunk)


def rapidgzip_regions(archive, index, raw, offsets, timed):
    original = raw.read_bytes()
    chunk = 64 << 10
    with rapidgzip.RapidgzipFile(str(archive), parallelization=1, chunk_size=chunk) as reader:
        reader.import_index(str(index))
        require(reader.block_offsets_complete(), "rapidgzip incomplete index")

        def batch(measure):
            times = []
            for offset in offsets:
                start = time.perf_counter_ns()
                reader.seek(offset)
                decoded = reader.read(4096)
                elapsed = time.perf_counter_ns() - start
                require(decoded == original[offset:offset + 4096], "rapidgzip region differs")
                if measure:
                    times.append(elapsed)
            return times

        if not timed:
            require(reader.read() == original, "rapidgzip indexed round trip differs")
            batch(False)
            return None
        stop = time.perf_counter() + BATCH
        while time.perf_counter() < stop:
            batch(False)
        return [batch(True) for _ in range(5)]


def batches(cases):
    def batch(case):
        command, env = case
        start = time.perf_counter()
        loops = 0
        while True:
            run(command, output=subprocess.DEVNULL, env=env)
            loops += 1
            elapsed = time.perf_counter() - start
            if elapsed >= BATCH:
                return elapsed / loops

    for case in cases:
        batch(case)
    samples = [[] for _ in cases]
    for round_id in range(5):
        order = list(range(len(cases)))
        shift = round_id % len(cases)
        order = order[shift:] + order[:shift]
        if round_id % 2:
            order.reverse()
        for idx in order:
            samples[idx].append(batch(cases[idx]))
    return samples


class AANoise(RuntimeError):
    def __init__(self, attempts):
        self.attempts = attempts
        super().__init__(f"A/A exceeds 5%: {[round(a['gap'] * 100, 3) for a in attempts]}")


def aa(test):
    attempts = []
    for _ in range(AA_ATTEMPTS):
        a, b = test()
        ma, mb = MEDIAN(a), MEDIAN(b)
        gap = abs(ma - mb) / ((ma + mb) / 2)
        attempts.append({"a": a, "b": b, "gap": gap})
        if gap <= AA_LIMIT:
            return attempts
    raise AANoise(attempts)


def qualify_axis(runner, timed, benchmark, identity=None):
    try:
        return benchmark()
    except AANoise as error:
        if runner != "macos-15" or not timed:
            raise
        print(f"{error}. No verdict; timings withheld.", flush=True)
        return {"status": "aa_noise", "aa": error.attempts, "accepted": False,
                "effect": None, "rows": []} | (identity() if identity else {})


def result(rows, attempts, effect):
    accepted = effect >= SCREEN and effect > attempts[-1]["gap"]
    return {"aa": attempts, "effect": effect, "accepted": accepted, "rows": rows}


class Pilot:
    def __init__(self, work):
        self.work = work
        self.bin = work / "bin"
        self.env = dict(os.environ, PATH=str(self.bin) + os.pathsep + os.environ["PATH"], LC_ALL="C")
        self.sources = work / "src"

    def command(self, tool, *args):
        return [str(self.bin / tool), *(str(arg) for arg in args)]

    def legacy_region(self, directory, raw, timed):
        archives = {codec: directory / f"region.{codec}" for codec in ("aceapex", "zstd", "bgzf")}
        run(self.command("aceapex", "c", "--in", raw, "--out", archives["aceapex"], "--level", 3, "--threads", 1),
            output=subprocess.DEVNULL,
            env=dict(self.env, ACEAPEX_BS="65536"))
        with archives["aceapex"].open("rb") as archive:
            header = archive.read(24)
        require(header[:8] == b"ACEPX2\0\0" and struct.unpack_from("<I", header, 20)[0] == 65536,
                "ACEAPEX did not use 64 KiB blocks")
        run(self.command("access", "encode-zstd", raw), output=archives["zstd"], env=self.env)
        run(self.command("bgzip", "-@", 1, "-l", 3, "-c", raw), output=archives["bgzf"], env=self.env)
        run(self.command("bgzip", "-r", archives["bgzf"]), env=self.env)
        sidecar = Path(str(archives["bgzf"]) + ".gzi")
        require(sidecar.stat().st_size > 8, "BGZF sidecar has no offsets")
        for codec, archive in archives.items():
            run(self.command("access", "region", raw, codec, archive, "check"), env=self.env)
        gz_path = directory / "region.gz"
        gz_index = directory / "region.gzi"
        gzip_archive(raw, gz_path)
        with rapidgzip.RapidgzipFile(str(gz_path), parallelization=1, chunk_size=64 << 10) as reader:
            reader.block_offsets()
            reader.export_index(str(gz_index))
        offsets = list(map(int, run(self.command("access", "offsets", raw), output=subprocess.PIPE, env=self.env).split()))
        require(len(offsets) == 256 and gz_index.stat().st_size > 0, "rapidgzip index or shared offsets missing")
        rapidgzip_regions(gz_path, gz_index, raw, offsets, timed=False)
        if not timed:
            return None

        def measure(codec):
            values = run(self.command("access", "region", raw, codec, archives[codec], "time"),
                         output=subprocess.PIPE, env=self.env)
            rows = [list(map(float, line.split())) for line in values.splitlines()]
            require(len(rows) == 5 and all(len(row) == 256 for row in rows), "region sample count")
            return rows

        attempts = aa(lambda: tuple([MEDIAN(row) for row in measure("zstd")] for _ in range(2)))
        rows = []
        sizes = {codec: archive.stat().st_size for codec, archive in archives.items()}
        sizes["bgzf"] += sidecar.stat().st_size
        sizes["rapidgzip"] = gz_path.stat().st_size + gz_index.stat().st_size
        for codec, size in sizes.items():
            sample = rapidgzip_regions(gz_path, gz_index, raw, offsets, True) if codec == "rapidgzip" else measure(codec)
            rows.append(dict(codec=codec, bytes=size,
                             p50=MEDIAN(MEDIAN(batch) for batch in sample) / 1000,
                             p99=MEDIAN(sorted(batch)[math.ceil(len(batch) * 0.99) - 1] for batch in sample) / 1000,
                             ns=sample))
        extremes = [row["p50"] for row in rows]
        return result(rows, attempts, max(extremes) / min(extremes) - 1)

    def region(self, directory, raw, original, timed, runner):
        cells = []
        for g in GRANULARITIES:
            try:
                cell = region_cell(self, directory / f"region-{g}", raw, original, g, 4096, timed, aa)
            except AANoise as error:
                if runner != "macos-15" or not timed:
                    raise
                # region_cell checks every codec's bytes before entering the A/A gate.
                print(f"Region block {g}: {error}. Timing withheld.", flush=True)
                cell = {"status": "aa_noise", "aa": error.attempts, "rows": [],
                        "offsets": region_offsets(len(original), 4096)}
            if timed:
                cells.append({"g": g, **cell})
        if not timed:
            return None
        rows = [row for cell in cells for row in cell["rows"]]
        accepted = [cell for cell in cells if cell["rows"]]
        worst = max(accepted or cells, key=lambda cell: cell["aa"][-1]["gap"])
        effect = max((max(p50) / min(p50) - 1 for p50 in ([r["p50"] for r in c["rows"]] for c in accepted)),
                     default=0.0)
        return result(rows, worst["aa"], effect) | {"cells": [{k: v for k, v in cell.items() if k != "rows"}
                                                              for cell in cells]}

    def parallel(self, directory, raw, original, timed):
        command = self.command
        archives = {codec: directory / f"single.{codec}" for codec in
                    ("aceapex", "xz", "bgzf", "rapidgzip", "pzstd", "kanzi", "bsc")}
        run(command("access", "encode-ace", raw), output=archives["aceapex"], env=self.env)
        ace = archives["aceapex"].read_bytes()
        require(ace[:12] == b"ACEPX2\0\0\x03\0\0\0", "ACEAPEX v3 archive expected")
        length, granule, blocks = struct.unpack_from("<QII", ace, 12)
        boundaries = struct.unpack_from(f"<{blocks + 1}Q", ace, 68)
        require(length == len(original) and granule > 0 and blocks >= max(WORKERS)
                and blocks == math.ceil(length / granule)
                and boundaries[0] == 0 and 68 + (blocks + 1) * 8 + boundaries[-1] == len(ace)
                and all(a < b for a, b in zip(boundaries, boundaries[1:])), "invalid ACEAPEX block index")
        run(command("xz", "-T2", "--block-size=256KiB", "-3", "-c", raw), output=archives["xz"], env=self.env)
        run(command("bgzip", "-@", 1, "-l", 3, "-c", raw), output=archives["bgzf"], env=self.env)
        gzip_archive(raw, archives["rapidgzip"])
        run(command("pzstd", "-p", 4, "-3", "-c", raw), output=archives["pzstd"], env=self.env)
        run(command("knz", "-c", "-i", raw, "-o", archives["kanzi"], "-l", 3, "-b", "256k", "-j", 1, "-v", 0), env=self.env)
        run(command("bsc", "e", raw, archives["bsc"], "-b1"), env=dict(self.env, OMP_NUM_THREADS="1"))

        def decode(codec, count, target):
            archive = archives[codec]
            if codec == "aceapex":
                return command("access", "decode-ace", archive, len(original), count)
            if codec == "xz":
                return command("xz", f"-T{count}", "-dc", archive)
            if codec == "bgzf":
                return command("bgzip", "-@", count, "-dc", archive)
            if codec == "rapidgzip":
                return command("rapidgzip", "-P", count, "-d", "-c", archive)
            if codec == "pzstd":
                return command("pzstd", "-p", count, "-dc", archive)
            if codec == "kanzi":
                return command("knz", "-d", "-i", archive, "-o", target, "-j", count, "-v", 0)
            return command("bsc", "d", archive, target)

        rows, cases = [], []
        target = directory / "decoded"
        for codec, archive in archives.items():
            for count in WORKERS:
                env = dict(self.env, OMP_NUM_THREADS=str(count)) if codec == "bsc" else self.env
                direct = codec in {"kanzi", "bsc"}
                run(decode(codec, count, target), output=subprocess.DEVNULL if direct else target, env=env)
                require(target.read_bytes() == original, f"{codec} with {count} workers differs")
                target.unlink()
                cases.append((decode(codec, count, "STDOUT" if codec == "kanzi" else os.devnull), env))
                rows.append(dict(codec=codec, workers=count, bytes=archive.stat().st_size))
        if not timed:
            return None

        attempts = aa(lambda: batches([cases[3], cases[3]]))
        for row, sample in zip(rows, batches(cases), strict=True):
            row.update(seconds=sample, mb_s=len(original) / MEDIAN(sample) / 1e6)
        rates = {codec: {row["workers"]: row["mb_s"] for row in rows if row["codec"] == codec} for codec in archives}
        audit = {str(n): json.loads(run(command("audit", "ace", archives["aceapex"], raw, n),
                                        output=subprocess.PIPE, env=self.env)) for n in WORKERS}
        for n in WORKERS:
            sample = audit[str(n)]
            require(sample["samples"] and len(sample["worker_cpu_ns"]) == n
                    and all(t > 0 for t in sample["worker_cpu_ns"]),
                    f"invalid ACEAPEX thread CPU evidence at budget {n}: {sample}")
        copies = {str(n): [float(run(command("audit", "copy", n), output=subprocess.PIPE, env=self.env))
                           for _ in range(3)] for n in WORKERS}
        return result(rows, attempts, max(rate[4] / rate[1] - 1 for rate in rates.values())) | {
            "ace_blocks": blocks, "ace_block_bytes": granule, "ace_audit": audit, "copy_mb_s": copies,
        }



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--runner", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--check-only", action="store_true")
    parser.add_argument("--region-only", action="store_true", help="validate the region grid in isolation")
    args = parser.parse_args()
    pilot = Pilot(args.work.resolve())
    data = pilot.work / "data"
    data.mkdir(exist_ok=True)
    payload = None
    enabled = ("region",) if args.region_only else enabled_axes()
    if "search" in enabled:
        search_dir = data / "search"
        search_dir.mkdir()
        search = Search(pilot, search_dir)
        search.prepare()
    for stage in ("check", "time"):
        timed = stage == "time"
        if timed and args.check_only:
            break
        directory = data / stage
        directory.mkdir()
        raw = directory / "fixture"
        original = fixture(raw, 24 if timed else 4)
        axes = {}
        for axis in enabled:
            print(f"{stage} {axis}", flush=True)
            if axis == "parallel":
                axes[axis] = qualify_axis(
                    args.runner, timed, lambda: pilot.parallel(directory, raw, original, timed))
            elif axis == "search":
                axes[axis] = qualify_axis(
                    args.runner, timed, lambda: search_benchmark(search, timed, aa, result),
                    lambda: search_identity(search))
            else:
                axes[axis] = pilot.region(directory, raw, original, timed, args.runner)
        payload = dict(runner=args.runner, platform=platform.platform(), machine=platform.machine(),
                       cpus=os.cpu_count(), mode=stage, input_bytes=len(original), input_sha256=sha(original), axes=axes)
    args.output.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
