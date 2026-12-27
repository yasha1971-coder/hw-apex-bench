#!/usr/bin/env python3
"""Recreate exact historical anchors and requested new typed buffers."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import numpy as np

MIB = 1 << 20
SOURCE_SHA = "cf790a87057dfdf126f9b314d9ec71d407afdedbe71c79e2b14c903d024ce0b9"
ANCHORS = {
    "seed0-1MiB-u16": "47f9064d6b70d65fff3d924a71a80ffa06f275443620beda741f184955acc403",
    "seed0-16MiB-u16": "61593e398fc27137ad989b77ff435eadc9d6f9496faf24c5e2e12c138c21d5da",
    "terrain-4MiB-i16-old": "b891286f6f6de94b873d3140290356295344fd899447092cd8a65abab29ca65b",
}
TYPES = {"u16": "<u2", "f32": "<f4", "f64": "<f8"}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prior", type=Path)
    parser.add_argument("followup", type=Path)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    if np.__version__ != "1.26.4":
        raise ValueError(f"Expected NumPy 1.26.4, found {np.__version__}")
    dest = args.work / "inputs"
    dest.mkdir(exist_ok=False)
    sequence = np.cumsum(np.random.default_rng(0).integers(0, 3, 16 * MIB))
    source = (args.followup / "N46E007.hgt.gz").read_bytes()
    if digest(source) != SOURCE_SHA:
        raise ValueError("terrain source SHA differs")
    raster = np.frombuffer(gzip.decompress(source), dtype=">i2").reshape(3601, 3601)
    terrain = raster[256:3328, 256:3328].reshape(-1)
    if terrain.min() < 0 or terrain.max() > 65535:
        raise ValueError("terrain u16 conversion would change values")
    rows = []

    def emit(name, data, dtype, description, old_path=None):
        payload = data.tobytes(order="C")
        sha = digest(payload)
        if name in ANCHORS:
            if sha != ANCHORS[name] or old_path is None or digest(old_path.read_bytes()) != sha:
                raise ValueError(f"historical anchor differs: {name}")
        filename = f"{name}.bin"
        (dest / filename).write_bytes(payload)
        rows.append({"id": name, "file": filename, "dtype": dtype, "typesize": data.dtype.itemsize,
                     "bytes": len(payload), "sha256": sha, "historical_anchor": name in ANCHORS,
                     "source": description})

    for label, series, description in (("seed0", sequence, "PCG64 seed 0, cumsum of integers [0,3)"),
                                        ("terrain", terrain, "N46E007.hgt, rows/cols [256,3328), row-major")):
        for mib in (1, 16):
            for dtype, code in TYPES.items():
                values = series[:mib * MIB // np.dtype(code).itemsize].astype(code)
                name = f"{label}-{mib}MiB-{dtype}"
                old = args.prior / f"input-{mib}MiB-u2.bin" if name in ANCHORS else None
                if values.nbytes != mib * MIB:
                    raise ValueError(f"wrong buffer size: {name}")
                emit(name, values, dtype, description, old)
    old = raster[1280:2304, 768:2816].astype("<i2")
    emit("terrain-4MiB-i16-old", old, "i16", "N46E007.hgt, original rows [1280,2304), cols [768,2816)",
         args.followup / "terrain-4MiB-i2.bin")
    result = {"numpy": np.__version__, "source_terrain_sha256": SOURCE_SHA,
              "terrain_window_min": int(terrain.min()), "terrain_window_max": int(terrain.max()),
              "inputs": rows}
    (args.work / "inputs.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"INPUTS_PASS {len(rows)} ({sum(row['historical_anchor'] for row in rows)} historical anchors)")


if __name__ == "__main__":
    main()
