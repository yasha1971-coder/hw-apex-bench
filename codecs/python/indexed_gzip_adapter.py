"""Plain gzip + external indexed_gzip seek points (untimed Python reader)."""

import argparse
import gzip
import importlib.metadata
import json
from pathlib import Path
import shutil
import sys
import zlib

import indexed_gzip

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'harness'))
from region_phases import verify_phases


VERSION = "1.10.3"
SPACING = 4 * 1024 * 1024
COPY_BLOCK = 1024 * 1024


def sidecar(archive):
    return Path(str(archive) + ".gzidx")


def open_reader(archive, *, with_index=True):
    options = {"index_file": str(sidecar(archive))} if with_index else {}
    return indexed_gzip.IndexedGzipFile(
        filename=str(archive), spacing=SPACING, auto_build=False, **options
    )


def compress(source, archive):
    # One RFC 1952 member; suppress original filename and wall clock metadata.
    with source.open("rb") as raw, archive.open("wb") as out:
        with gzip.GzipFile(filename="", fileobj=out, mode="wb", compresslevel=6, mtime=0) as member:
            shutil.copyfileobj(raw, member, COPY_BLOCK)
    with open_reader(archive, with_index=False) as reader:
        reader.build_full_index()
        reader.export_index(str(sidecar(archive)))


def restore(archive, destination):
    # Bounded reads also cover the valid empty gzip member.
    with open_reader(archive) as reader, destination.open("wb") as out:
        shutil.copyfileobj(reader, out, COPY_BLOCK)


def read_exact(reader, offset, length):
    if offset < 0 or length < 0:
        raise ValueError("negative byte offset or length")
    if reader.seek(offset) != offset:
        raise ValueError("offset beyond end of gzip member")
    result = reader.read(length)
    if len(result) != length:
        raise ValueError("range beyond end of gzip member")
    return result


def region(archive, offset, length, output):
    with open_reader(archive) as reader:
        result = read_exact(reader, offset, length)
    output.write_bytes(result)


def check_regions(archive, source):
    size = source.stat().st_size
    with open_reader(archive) as reader, source.open("rb") as plain:
        # Actual imported index checkpoints can follow the requested spacing:
        # zlib needs a DEFLATE block boundary. EOF is not a usable checkpoint.
        offsets = [decoded for decoded, _ in reader.seek_points() if 0 < decoded < size]
        if not offsets or offsets[0] < SPACING:
            raise ValueError("long fixture did not create the expected interior checkpoint")
        cases = [(size - 97, 97)]  # initial seek is past at least one checkpoint
        for offset in offsets:
            cases.extend(((offset - 17, 33), (offset + 1, min(4096, size - offset - 1))))
        cases.extend(((19, 127), (size, 0)))  # backward seek and exact EOF
        for offset, length in cases:
            plain.seek(offset)
            if read_exact(reader, offset, length) != plain.read(length):
                raise ValueError(f"imported-index region differs at byte {offset}")
    print(json.dumps({"checks": len(cases), "checkpoint_offsets": offsets, "index_spacing": SPACING}))


def region_phases(archive, source):
    result = verify_phases(source, lambda: open_reader(archive), read_exact)
    result.update(index_source='imported-sidecar', embedded_index_bytes=0)
    print(json.dumps(result))


def build_artifacts():
    wheel = importlib.metadata.distribution("indexed_gzip")
    files = [
        wheel.locate_file(p).resolve()
        for p in wheel.files
        if p.suffix in (".py", ".so") or p.name in ("METADATA", "RECORD", "WHEEL")
    ]
    paths = {Path(sys.executable).resolve(), Path(gzip.__file__).resolve(), *files}
    if getattr(zlib, "__file__", None):
        paths.add(Path(zlib.__file__).resolve())
    print(json.dumps(sorted(map(str, paths))))


def main():
    if indexed_gzip.__version__ != VERSION:
        raise RuntimeError("indexed_gzip runtime version differs from pinned release")
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    for name, arguments in {
        "compress": ("source", "archive"),
        "restore": ("archive", "destination"),
        "region": ("archive", "offset", "length", "output"),
        "check-regions": ("archive", "source"),
        "region-phases": ("archive", "source"),
        "build-artifacts": (),
    }.items():
        p = sub.add_parser(name)
        for argument in arguments:
            p.add_argument(argument, type=int if argument in ("offset", "length") else Path)
    args = vars(parser.parse_args())
    op = args.pop("operation")
    handlers = {
        "compress": compress, "restore": restore, "region": region,
        "check-regions": check_regions, "region-phases": region_phases, "build-artifacts": build_artifacts,
    }
    handlers[op](**args)


if __name__ == "__main__":
    main()
