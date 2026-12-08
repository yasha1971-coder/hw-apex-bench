"""Matched independent frames, persistent readers and in-memory archives."""

import io
import json
import math
import os
import random
import statistics
import struct
import subprocess
import sys
import time
import zlib
from pathlib import Path

import rapidgzip

CODECS = ("aceapex", "aceapex-interactive", "zstd", "bgzf", "rapidgzip")
GRANULARITIES = (4096, 16384, 65536)
MEDIAN = statistics.median


def offsets(size, request):
    rng = random.Random(702)
    boundary = [0, 4094, 16382, 65534, size - request]
    return boundary + [rng.randrange(size - request + 1) for _ in range(256 - len(boundary))]


def bgzf_members(source, archive, index, g):
    entries = []
    with source.open("rb") as raw, archive.open("wb") as output:
        decoded = 0
        while block := raw.read(g):
            if decoded:
                entries.append((output.tell(), decoded))
            encoder = zlib.compressobj(3, zlib.DEFLATED, -15)
            body = encoder.compress(block) + encoder.flush()
            member_size = len(body) + 26
            if member_size > 65536:
                raise ValueError(f"BGZF member at {decoded} cannot represent an exact {g}-byte block")
            output.write(bytes.fromhex("1f8b08040000000000ff060042430200"))
            output.write(struct.pack("<H", member_size - 1))
            output.write(body)
            output.write(struct.pack("<II", zlib.crc32(block), len(block)))
            decoded += len(block)
        output.write(bytes.fromhex("1f8b08040000000000ff0600424302001b0003000000000000000000"))
    index.write_bytes(struct.pack("<Q", len(entries)) + b"".join(struct.pack("<QQ", *e) for e in entries))


class CountingBytes(io.BytesIO):
    archive_bytes = 0

    def read(self, *args):
        data = super().read(*args)
        self.archive_bytes += len(data)
        return data

    def readinto(self, buffer):
        size = super().readinto(buffer)
        self.archive_bytes += size
        return size


def rapid(archive, index, original, requests, g, request, mode, batches=5):
    ram = CountingBytes(archive.read_bytes()) if mode == "count" else io.BytesIO(archive.read_bytes())
    with rapidgzip.RapidgzipFile(ram, parallelization=1, chunk_size=g,
                               io_read_method=rapidgzip.IOReadMethod.LOCKED_READ_AND_SEEK) as reader:
        with index.open("rb") as index_file:
            reader.import_index(index_file)
        if not reader.block_offsets_complete():
            raise RuntimeError("rapidgzip index incomplete")
        if mode == "check":
            for start in range(0, len(original), g):
                if reader.read(g) != original[start:start + g]:
                    raise RuntimeError("rapidgzip round trip differs")

        def batch():
            result = []
            for start in requests:
                before = getattr(ram, "archive_bytes", 0)
                decoded_before = rapidgzip.cab_decoded_bytes() if mode == "count" else 0
                start_ns = time.perf_counter_ns()
                reader.seek(start)
                value = reader.read(request)
                elapsed = time.perf_counter_ns() - start_ns
                if value != original[start:start + request]:
                    raise RuntimeError("rapidgzip region differs")
                result.append((ram.archive_bytes - before, rapidgzip.cab_decoded_bytes() - decoded_before)
                              if mode == "count" else elapsed)
            return result

        if mode == "time":
            deadline = time.monotonic() + 0.25
            while time.monotonic() < deadline:
                batch()
            return [batch() for _ in range(batches)]
        return batch()


def prepare(pilot, directory, raw, g):
    directory.mkdir(parents=True, exist_ok=True)
    paths = archives(directory)
    for codec, level in (("aceapex", 3), ("aceapex-interactive", 2)):
        subprocess.run(pilot.command(codec, "c", "--in", raw, "--out", paths[codec][0], "--level", level,
                                     "--threads", 1), env=pilot.env | {"ACEAPEX_BS": str(g), "LIT_CHUNK": "65536",
                                                                     "FSE_CHUNK": "4096"},
                       check=True, stdout=subprocess.DEVNULL)
    zst, _ = paths["zstd"]
    with zst.open("wb") as output:
        subprocess.run(pilot.command("access", "encode-zstd", raw, g), env=pilot.env, check=True, stdout=output)
    bgzf_members(raw, *paths["bgzf"], g)
    return paths


def archives(directory):
    bgzf = (directory / "bgzf", directory / "bgzf.gzi")
    return {"aceapex": (directory / "ace", None), "aceapex-interactive": (directory / "interactive", None),
            "zstd": (directory / "zst", None), "bgzf": bgzf, "rapidgzip": bgzf}


def work_counts(pilot, codec, raw, archive, index, g, request, trace):
    if codec == "rapidgzip":
        audit_path = pilot.work / "rapid-counter"
        env = pilot.env | {"PYTHONPATH": str(audit_path) + os.pathsep + pilot.env.get("PYTHONPATH", "")}
        command = [sys.executable, str(Path(__file__).resolve()), *map(str, (archive, index, raw, trace, g, request))]
        return json.loads(subprocess.check_output(command, env=env))
    command = pilot.command("region-count", raw, codec, archive, index or "-", g, request, trace, "count", 5)
    return [list(map(int, row.split())) for row in subprocess.check_output(command, env=pilot.env).splitlines()]


def cell(pilot, directory, raw, original, g, request, timed, aa, archives=None, verify=True):
    requests = offsets(len(original), request)
    trace = directory / f"reads-{g}-{request}.txt"
    if archives is None:
        archives = prepare(pilot, directory, raw, g)
    trace.write_text("\n".join(map(str, requests)) + "\n", encoding="ascii")

    def run(codec, mode, batches=5):
        archive, index = archives[codec]
        if codec == "rapidgzip":
            return rapid(archive, index, original, requests, g, request, mode, batches)
        command = pilot.command("region-time", raw, codec, archive, index or "-", g, request, trace, mode, batches)
        output = subprocess.run(command, stdout=subprocess.PIPE, env=pilot.env, check=True).stdout.splitlines()
        return [list(map(int, line.split())) for line in output]

    if verify:
        for codec in CODECS:
            run(codec, "check")
    if not timed:
        return None
    attempts = aa(lambda: tuple([MEDIAN(row) for row in run("zstd", "time")] for _ in range(2)))
    rows = []
    for codec, (archive, index) in archives.items():
        ns = run(codec, "time")
        counts = work_counts(pilot, codec, raw, archive, index, g, request, trace)
        if len(ns) != 5 or any(len(batch) != len(requests) for batch in ns) or len(counts) != len(requests):
            raise RuntimeError("region receipt incomplete")
        decoded = [pair[1] for pair in counts]
        stored = archive.stat().st_size + (index.stat().st_size if index else 0)
        rows.append(dict(codec=codec, g=g, request=request,
                         bytes=stored, stored_pct=100 * stored / len(original),
                         p50=MEDIAN(MEDIAN(batch) for batch in ns) / 1000,
                         p99=MEDIAN(sorted(batch)[math.ceil(len(batch) * 0.99) - 1] for batch in ns) / 1000,
                         archive_bytes=MEDIAN(pair[0] for pair in counts),
                         decoded_bytes=MEDIAN(decoded),
                         ns=ns, work=counts))
    return {"aa": attempts, "offsets": requests, "rows": rows}


if __name__ == "__main__":
    archive, index, raw, trace = map(Path, sys.argv[1:5])
    g, request = map(int, sys.argv[5:])
    requests = [int(offset) for offset in trace.read_text().splitlines()]
    print(json.dumps(rapid(archive, index, raw.read_bytes(), requests, g, request, "count")))
