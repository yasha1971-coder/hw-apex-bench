"""Untimed qualification and pinned runtime receipts for two readers."""
import bz2
import importlib
from importlib import metadata
import json
from pathlib import Path
import shutil
import struct
import sys

# -I does not put the script directory on sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "harness"))
from region_phases import verify_phases

PINS = {"indexed_bzip2": "2.0.1", "indexed_zstd": "1.7.2"}
COPY = 1024 * 1024


def sidecar(archive):
    return Path(str(archive) + ".bz2idx")


def reader(archive, *, indexed=True):
    if NAME == "indexed_bzip2":
        f = MODULE.IndexedBzip2File(str(archive), parallelization=1)
        try:
            if indexed:
                f.import_index(str(sidecar(archive)))
            return f
        except BaseException:
            f.close()
            raise
    return MODULE.IndexedZstdFile(str(archive))


def read_range(f, offset, count):
    if offset < 0 or count < 0 or f.seek(offset) != offset:
        raise ValueError("invalid range")
    data = f.read(count)
    if len(data) != count:
        raise ValueError("short range")
    return data


def seek_table_bytes(archive):
    with archive.open("rb") as f:
        f.seek(-9, 2)
        n, descriptor, magic = struct.unpack("<IBI", f.read(9))
        size = 17 + n * (12 if descriptor & 128 else 8)
        if magic != 0x8F92EAB1 or descriptor & 0x7c or size > f.tell():
            raise ValueError("missing or invalid seekable zstd footer")
        f.seek(-size, 2)
        if struct.unpack("<II", f.read(8)) != (0x184D2A5E, size - 8):
            raise ValueError("invalid seekable zstd table")
        return size


def build_bzip2(source, archive):
    with source.open("rb") as raw, bz2.BZ2File(archive, "wb", compresslevel=1) as f:
        shutil.copyfileobj(raw, f, COPY)
    with reader(archive, indexed=False) as f:
        f.block_offsets()
        if not f.block_offsets_complete():
            raise ValueError("bzip2 index was not completed")
        f.export_index(str(sidecar(archive)))


def main():
    global NAME, MODULE
    NAME, op, *args = sys.argv[1:]
    dist = metadata.distribution(NAME)
    if dist.version != PINS[NAME]:
        raise ValueError("reader version mismatch")
    MODULE = importlib.import_module(NAME)
    if op == "build-artifacts":
        paths = {Path(sys.executable).resolve(), Path(MODULE.__file__).resolve()}
        paths.update(dist.locate_file(p).resolve() for p in dist.files
                     if p.name in ("METADATA", "WHEEL", "RECORD") or ".so" in p.name)
        if NAME == "indexed_bzip2":
            import _bz2
            paths.add(Path(bz2.__file__).resolve())
            if getattr(_bz2, "__file__", None):
                paths.add(Path(_bz2.__file__).resolve())
        print(json.dumps(sorted(map(str, paths))))
        return
    a = Path(args[0])
    if op == "compress":
        build_bzip2(a, Path(args[1]))
    elif op == "restore":
        with reader(a) as f, Path(args[1]).open("wb") as out:
            shutil.copyfileobj(f, out, COPY)
    elif op == "region":
        with reader(a) as f:
            Path(args[3]).write_bytes(read_range(f, int(args[1]), int(args[2])))
    elif op == "region-phases":
        result = verify_phases(args[1], lambda: reader(a), read_range)
        result["index_source"] = "imported-sidecar" if NAME == "indexed_bzip2" else "lazy-frame-scan"
        result["embedded_index_bytes"] = seek_table_bytes(a) if NAME == "indexed_zstd" else 0
        print(json.dumps(result))
    else:
        raise ValueError("unknown operation")


if __name__ == "__main__":
    main()
