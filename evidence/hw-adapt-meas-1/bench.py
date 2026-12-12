#!/usr/bin/env python3
"""Check and time persistent region readers on the locked HW-RAPIDGZ-1 trace."""
import argparse
from contextlib import contextmanager
import hashlib
import importlib.util
import io
import json
from math import ceil
from pathlib import Path
from statistics import median
import subprocess
from time import monotonic_ns, perf_counter_ns

import blosc2
import indexed_gzip
import numpy as np

REFERENCE = Path(__file__).resolve().parents[1] / "hw-rapidgz-1"
spec = importlib.util.spec_from_file_location("rapidgz_bench", REFERENCE / "bench.py")
rapid = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rapid)

CHUNK = 65536
SPACINGS = (262144, 4194304)
GZIP_SHA = "3a25bffbc90fecd0a99a0ae2bb8e7b19419f2dba2ec8306af9fd980e5594eec0"
TRACE_SHA = "df204b4863f3373bc84b6522fa6fb5652d58036630ee33535e42f8e176e26cc2"
NATIVE = dict(rapid.BASELINES, zstd=("zst", None))
BLOSC = {f"blosc2-{codec.name.lower()}-{block}": (codec, block)
         for codec in (blosc2.Codec.LZ4, blosc2.Codec.ZSTD) for block in (16384, CHUNK)}
INDEXED = {f"indexed-gzip-{spacing}": spacing for spacing in SPACINGS}
ALIASES = {"indexed-gzip-262144-AA": "indexed-gzip-262144",
           "blosc2-zstd-65536-AA": "blosc2-zstd-65536"}
RAPID = "rapidgzip-4194304"
CHECK = rapid.require


def write_json(path, content):
    path.write_text(json.dumps(content, indent=2) + "\n", encoding="utf-8")


def native_command(args, name, mode):
    region = args.region / "chr1-16384"
    data, index = NATIVE[name]
    return [str(args.region / "bin/region-time"), str(args.raw), name, str(region / data),
            str(region / index) if index else "-", "16384", str(rapid.READ),
            str(REFERENCE / "offsets.txt"), mode, "1"]


def open_blosc(data):
    start = perf_counter_ns()
    frame = blosc2.schunk_from_cframe(data, copy=False)
    frame.dparams = blosc2.DParams(nthreads=1)
    return frame, perf_counter_ns() - start


def build_blosc(path, original, codec, block):
    frame = blosc2.SChunk(
        chunksize=CHUNK, contiguous=True,
        cparams=blosc2.CParams(codec=codec, clevel=3, blocksize=block,
                              typesize=1, filters=[blosc2.Filter.NOFILTER] * 6, nthreads=1,
                              use_dict=False, splitmode=blosc2.SplitMode.NEVER_SPLIT),
        dparams=blosc2.DParams(nthreads=1),
    )
    for offset in range(0, len(original), CHUNK):
        frame.append_data(np.frombuffer(original[offset:offset + CHUNK], dtype=np.uint8))
    path.write_bytes(frame.to_cframe())
    resident = path.read_bytes()
    restored, _ = open_blosc(resident)
    CHECK(restored.chunksize == CHUNK and restored.cparams.codec == codec, "wrong Blosc2 profile")
    digest = hashlib.sha256()
    full_blocks = set()
    for number in range(restored.nchunks):
        if (number + 1) * CHUNK <= len(original):
            full_blocks.add(int.from_bytes(restored.get_chunk(number)[8:12], "little"))
        digest.update(restored.decompress_chunk(number))
    CHECK(full_blocks == {block}, f"wrong Blosc2 internal block size: {full_blocks}")
    CHECK(digest.hexdigest() == rapid.CHR1_SHA, "Blosc2 full restoration differs")
    return {"archive": rapid.file_info(path), "chunk_bytes": CHUNK, "block_bytes": block,
            "chunks": restored.nchunks}


@contextmanager
def open_gzip(name, resident, index):
    if name in INDEXED:
        reader = indexed_gzip.IndexedGzipFile(fileobj=io.BytesIO(resident), spacing=INDEXED[name],
                                             auto_build=False)
    else:
        reader = rapid.gzip_reader(resident, SPACINGS[-1])
    with reader:
        stream = io.BytesIO(index)
        start = perf_counter_ns()
        if name in INDEXED:
            reader.import_index(fileobj=stream)
        else:
            reader.import_index(stream)
        elapsed = perf_counter_ns() - start
        yield reader, elapsed


def prepare(args, original):
    manifest_path = args.work / "manifest.json"
    CHECK(not manifest_path.exists(), "work already prepared")
    args.work.mkdir(parents=True, exist_ok=True)
    archive = args.work / "chr1.gz"
    with archive.open("wb") as stream:
        subprocess.run(["gzip", "-n", "-6", "-c", str(args.raw)], stdout=stream, check=True)
    resident = archive.read_bytes()
    CHECK(len(resident) == 74778108 and hashlib.sha256(resident).hexdigest() == GZIP_SHA,
          "gzip differs from the preserved HW-RAPIDGZ-1 archive")

    readers = {}
    for name, spacing in {**INDEXED, RAPID: SPACINGS[-1]}.items():
        path = args.work / f"{name}.idx"
        if name in INDEXED:
            with indexed_gzip.IndexedGzipFile(fileobj=io.BytesIO(resident), spacing=spacing,
                                              auto_build=False) as reader:
                reader.build_full_index()
                points = list(reader.seek_points())
                reader.export_index(filename=str(path))
            unit = "compressed bytes"
        else:
            with rapid.gzip_reader(resident, spacing) as reader:
                points = sorted((raw, compressed) for compressed, raw in reader.block_offsets().items())
                CHECK(reader.block_offsets_complete(), "rapidgzip index incomplete")
                reader.export_index(str(path), index_format=rapid.rapidgzip.IndexFormat.GZTOOL)
            unit = "compressed bits"
        CHECK(points[0][0] == 0 and points[-1][0] == len(original), f"bad seek points: {name}")
        with open_gzip(name, resident, path.read_bytes()) as (reader, _):
            CHECK(hashlib.file_digest(reader, "sha256").hexdigest() == rapid.CHR1_SHA,
                  f"{name} full restoration differs")
        readers[name] = {"index": rapid.file_info(path), "archive": rapid.file_info(archive),
                         "spacing_bytes": spacing, "seek_points": points, "compressed_unit": unit}
        print(f"checked {name}", flush=True)

    for name, (codec, block) in BLOSC.items():
        readers[name] = build_blosc(args.work / f"{name}.b2", original, codec, block)
        print(f"checked {name}", flush=True)
    for name, (data, index) in NATIVE.items():
        subprocess.run(native_command(args, name, "check"), check=True)
        region = args.region / "chr1-16384"
        readers[name] = {"archive": rapid.file_info(region / data),
                         "index": rapid.file_info(region / index) if index else None,
                         "block_bytes": 16384}
        print(f"checked {name}", flush=True)
    write_json(manifest_path, {
        "raw": rapid.file_info(args.raw), "trace": rapid.file_info(REFERENCE / "offsets.txt"),
        "region_time": rapid.file_info(args.region / "bin/region-time"), "readers": readers,
        "numpy": np.__version__, "blosc2": blosc2.__version__,
        "indexed_gzip": indexed_gzip.__version__, "rapidgzip": rapid.rapidgzip.__version__,
        "gnu_gzip": subprocess.check_output(["gzip", "--version"], text=True).splitlines()[0],
    })


def time_queries(read_region, original, offsets):
    records = []
    deadline = monotonic_ns() + 250_000_000
    while monotonic_ns() < deadline:
        for offset in offsets[-16:]:
            read_region(offset)
    for offset in offsets:
        start = perf_counter_ns()
        result = read_region(offset)
        records.append(perf_counter_ns() - start)
        CHECK(result == original[offset:offset + rapid.READ], f"region differs at {offset}")
    return records


def latency(records, name, p):
    return median(p(row["request_ns"]) for row in records if row["reader"] == name)


def p99(samples):
    return sorted(samples)[ceil(0.99 * len(samples)) - 1]


def timing(args, original, offsets):
    manifest = json.loads((args.work / "manifest.json").read_text(encoding="utf-8"))
    CHECK(rapid.file_info(REFERENCE / "offsets.txt") == manifest["trace"], "trace changed")
    gzip_data = (args.work / "chr1.gz").read_bytes()
    CHECK(hashlib.sha256(gzip_data).hexdigest() == GZIP_SHA, "gzip changed")
    indexes = {name: (args.work / f"{name}.idx").read_bytes() for name in (*INDEXED, RAPID)}
    frames = {name: (args.work / f"{name}.b2").read_bytes() for name in BLOSC}
    for blobs, key in ((indexes, "index"), (frames, "archive")):
        CHECK(all(hashlib.sha256(data).hexdigest() == manifest["readers"][name][key]["sha256"]
                  for name, data in blobs.items()), f"prepared {key} changed")

    records = []
    names = [*INDEXED, RAPID, *BLOSC, *NATIVE, *ALIASES]
    args.output.write_text("", encoding="utf-8")
    with args.output.open("a", encoding="utf-8") as stream:
        for step in range(5):
            for label in names[step:] + names[:step]:
                name = ALIASES.get(label, label)
                setup_ns = None
                if name in NATIVE:
                    stdout = subprocess.check_output(native_command(args, name, "time"), text=True)
                    samples = list(map(int, stdout.split()))
                elif name in frames:
                    frame, setup_ns = open_blosc(frames[name])
                    samples = time_queries(lambda pos: frame.get_slice(pos, pos + rapid.READ),
                                           original, offsets)
                else:
                    with open_gzip(name, gzip_data, indexes[name]) as (reader, setup_ns):
                        def read_region(pos):
                            reader.seek(pos)
                            return reader.read(rapid.READ)
                        samples = time_queries(read_region, original, offsets)
                CHECK(len(samples) == len(offsets) and min(samples) > 0, "invalid timing sample")
                row = {"round": step + 1, "reader": label, "setup_ns": setup_ns, "request_ns": samples}
                records.append(row)
                stream.write(json.dumps(row) + "\n")
                stream.flush()
                print(f"round {step + 1}: {label}", flush=True)

    gaps = {}
    for label, name in ALIASES.items():
        a = latency(records, label, median)
        b = latency(records, name, median)
        gaps[name] = abs(a - b) / ((a + b) / 2)
    write_json(args.output.with_suffix(".summary.json"), {
        "aa": gaps,
        "readers": {name: {"p50_ns": latency(records, name, median),
                           "p99_ns": latency(records, name, p99),
                           "setup_ns": median(row["setup_ns"] for row in records if row["reader"] == name)
                           if name not in NATIVE else None}
                    for name in names},
    })
    if max(gaps.values()) > 0.05:
        raise SystemExit(76)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "time"))
    parser.add_argument("raw", type=Path)
    parser.add_argument("region", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("output", type=Path, nargs="?")
    args = parser.parse_args()
    CHECK((indexed_gzip.__version__, blosc2.__version__, rapid.rapidgzip.__version__)
          == ("1.10.3", "4.17.0", "0.16.2"), "wrong Python codec versions")
    blosc2.set_nthreads(1)
    original = args.raw.read_bytes()
    CHECK(hashlib.sha256(original).hexdigest() == rapid.CHR1_SHA, "wrong chr1")
    trace = REFERENCE / "offsets.txt"
    CHECK(rapid.file_info(trace)["sha256"] == TRACE_SHA, "wrong trace")
    offsets = list(map(int, trace.read_text(encoding="ascii").splitlines()))
    CHECK(len(offsets) == 1000 and all(0 <= offset <= len(original) - rapid.READ
                                      for offset in offsets), "invalid trace")
    if args.mode == "prepare":
        prepare(args, original)
    else:
        timing(args, original, offsets)


if __name__ == "__main__":
    main()
