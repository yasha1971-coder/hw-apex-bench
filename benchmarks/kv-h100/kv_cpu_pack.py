"""Make independent open-profile archives and measure single-thread CPU baselines."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes as c
import ctypes.util
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import time


FRAME = 128 * 1024
INDEX = 40


def api(lib, name, result, *args):
    func = getattr(lib, name)
    func.restype = result
    func.argtypes = args
    return func


def cpu_rows(data, archive_api):
    size, pointer, integer = c.c_size_t, c.c_void_p, c.c_int
    zstd = c.CDLL(ctypes.util.find_library("zstd"))
    az = c.CDLL(str(archive_api))
    zenc = api(zstd, "ZSTD_compress", size, pointer, size, pointer, size, integer)
    zdec = api(zstd, "ZSTD_decompress", size, pointer, size, pointer, size)
    zerr = api(zstd, "ZSTD_isError", c.c_uint, size)
    zbound = api(zstd, "ZSTD_compressBound", size, size)
    aenc = api(az, "aceapex_compress", c.c_int64, pointer, size, pointer, size, integer, integer)
    adec = api(az, "aceapex_decompress_mt", c.c_int64, pointer, size, pointer, size, integer)
    abound = api(az, "aceapex_compress_bound", size, size)
    frames = [data[start:start + FRAME] for start in range(0, len(data), FRAME)]
    decoded = [c.create_string_buffer(FRAME) for _ in frames]
    for name, level, bound in (("zstd-1", 1, zbound), ("zstd-3", 3, zbound), ("aceapex-13", 13, abound)):
        ace = level == 13
        capacity = bound(FRAME)
        packed = []
        buffer = c.create_string_buffer(capacity)
        for frame in frames:
            if ace:
                n = aenc(frame, FRAME, buffer, capacity, level, 1)
            else:
                n = zenc(buffer, capacity, frame, FRAME, level)
            if n <= 0 or n > capacity or (not ace and zerr(n)):
                raise ValueError(f"{name} compression failed")
            packed.append(buffer.raw[:n])

        def decode():
            start = time.perf_counter_ns()
            if ace:
                sizes = [adec(frame, len(frame), output, FRAME, 1)
                         for output, frame in zip(decoded, packed, strict=True)]
            else:
                sizes = [zdec(output, FRAME, frame, len(frame))
                         for output, frame in zip(decoded, packed, strict=True)]
            elapsed = time.perf_counter_ns() - start
            if sizes != [FRAME] * len(frames):
                raise ValueError(f"{name} returned an invalid frame size")
            if any(output.raw != frame for output, frame in zip(decoded, frames, strict=True)):
                raise ValueError(f"{name} round trip failed")
            return elapsed / 1_000_000

        warm = 0.0
        while warm < 250:
            warm += decode()
        groups = {"A": [], "B": []}
        for group in "ABBAAB":
            groups[group].append(decode())
        yield {"codec": name, "path": "cpu-1t-frames", "raw_bytes": len(data),
               "stored_bytes": sum(map(len, packed)) + INDEX * len(frames), "byte_equal": True,
               "a_ms": groups["A"], "b_ms": groups["B"]}


def make_pack(data, pack, cli):
    frames = len(data) // FRAME
    env = os.environ | {"AX_PROFILE": "open"}
    with tempfile.TemporaryDirectory(dir=pack.parent) as directory:
        root = Path(directory)

        def encode(i):
            source, target = root / f"{i}.bin", root / f"{i}.aet"
            source.write_bytes(data[i * FRAME:(i + 1) * FRAME])
            subprocess.run([cli, "c", "--level", "12", "--threads", "1", "--in", source, "--out", target],
                           env=env, stdout=subprocess.DEVNULL, check=True)
            source.unlink()
            return target

        with ThreadPoolExecutor(max_workers=4) as pool:
            paths = list(pool.map(encode, range(frames)))
        with pack.open("xb") as destination:
            for path in paths:
                destination.write(struct.pack("<Q", path.stat().st_size))
            for path in paths:
                destination.write(path.read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("pack", type=Path)
    parser.add_argument("--build", type=Path, required=True)
    args = parser.parse_args()
    try:
        data = args.source.read_bytes()
        if not data or len(data) % FRAME:
            parser.error("input is not a nonempty 128-KiB frame sequence")
        for row in cpu_rows(data, args.build / "libaceapex.so"):
            print(json.dumps(row), flush=True)
        make_pack(data, args.pack, args.build / "aceapex")
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
