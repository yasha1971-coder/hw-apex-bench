"""An untimed Python SChunk adapter for contiguous, byte-addressed cframes."""
import argparse
from contextlib import nullcontext
import importlib.metadata
import json
import platform
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "harness"))
from region_phases import verify_phases

VERSION = "4.17.0"
CHUNK_SIZE = 65536
BLOCK_SIZE = 16384
LEVEL = 3
THREADS = 1
CONFIGURATION = {
    "input_domain": "bytes",
    "coordinate_domain": "byte",
    "qualification_region_phases": True,
    "reader_backend": "python-correctness",
    "layout": "contiguous-cframe",
    "codec": "ZSTD",
    "level": LEVEL,
    "clevel": LEVEL,
    "typesize": 1,
    "dtype": "uint8",
    "granularity": CHUNK_SIZE,
    "chunksize": CHUNK_SIZE,
    "blocksize": BLOCK_SIZE,
    "filter": "NOFILTER",
    "splitmode": "NEVER_SPLIT",
    "encoder_threads": THREADS,
    "decoder_threads": THREADS,
}


def platform_check():
    if (sys.implementation.name, sys.version_info[:2], sys.platform, platform.machine()) != (
        "cpython", (3, 12), "linux", "x86_64"
    ):
        raise ValueError("the pinned wheel lock needs Linux x86-64 and CPython 3.12")
    libc, version = platform.libc_ver()
    if libc != "glibc" or tuple(map(int, version.split(".")[:2])) < (2, 28):
        raise ValueError("the pinned wheel lock needs glibc >= 2.28")


def check_version():
    import blosc2

    if blosc2.__version__ != VERSION or importlib.metadata.version("blosc2") != VERSION:
        raise ValueError(f"expected Python-Blosc2 {VERSION}")
    return blosc2


def runtime_artifacts():
    # Capture the files actually loaded by this profile in the qualification receipt.
    import numpy

    blosc2 = check_version()
    paths = {Path(sys.executable)}
    for package in (blosc2, numpy):
        directory = Path(package.__file__).parent
        paths.update(p for p in directory.rglob("*.so") if p.is_file())
        paths.update(Path(package.__file__).parent / name for name in
                     (("__init__.py", "schunk.py") if package is blosc2 else ("__init__.py",)))
        metadata = importlib.metadata.distribution(package.__name__)
        paths.update(metadata.locate_file(p) for p in metadata.files
                     if p.name in ("METADATA", "WHEEL", "RECORD") and p.parent.name.endswith(".dist-info"))
    print(json.dumps(sorted(map(str, paths))))


def open_frame(blosc2, archive):
    frame = blosc2.open(archive.resolve(), mode="r", dparams=blosc2.DParams(nthreads=THREADS))
    if not isinstance(frame, blosc2.SChunk) or not frame.contiguous or frame.typesize != 1:
        raise ValueError("archive is not a contiguous byte SChunk cframe")
    return frame


def compress(blosc2, source, archive, granularity):
    import numpy as np

    if granularity != CHUNK_SIZE:
        raise ValueError(f"this fixed profile requires {CHUNK_SIZE}-byte chunks")
    frame = blosc2.SChunk(
        chunksize=CHUNK_SIZE, contiguous=True, urlpath=str(archive.resolve()), mode="w",
        cparams=blosc2.CParams(
            codec=blosc2.Codec.ZSTD, clevel=LEVEL, blocksize=BLOCK_SIZE,
            typesize=1, filters=[blosc2.Filter.NOFILTER] * 6, nthreads=THREADS,
            use_dict=False, splitmode=blosc2.SplitMode.NEVER_SPLIT,
        ),
        dparams=blosc2.DParams(nthreads=THREADS),
    )
    with source.open("rb") as raw:
        while data := raw.read(CHUNK_SIZE):
            frame.append_data(np.frombuffer(data, dtype=np.uint8))


def restore(blosc2, archive, output):
    frame = open_frame(blosc2, archive)
    with output.open("wb") as restored:
        for chunk in range(frame.nchunks):
            restored.write(frame.decompress_chunk(chunk))


def region(blosc2, archive, offset, length, output):
    frame = open_frame(blosc2, archive)
    if offset < 0 or length < 0 or offset > frame.nbytes or length > frame.nbytes - offset:
        raise ValueError("requested byte range is outside the archive")
    data = frame.get_slice(offset, offset + length) if length else b""
    if not isinstance(data, bytes) or len(data) != length:
        raise ValueError("SChunk.get_slice returned an unexpected byte count")
    output.write_bytes(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    for operation in ("configuration", "constraints", "platform_check", "runtime_artifacts", "runtime_version"):
        sub.add_parser(operation)
    encode = sub.add_parser("compress")
    encode.add_argument("source", type=Path)
    encode.add_argument("archive", type=Path)
    encode.add_argument("granularity", type=int)
    for operation in ("restore", "region"):
        read = sub.add_parser(operation)
        read.add_argument("archive", type=Path)
        if operation == "region":
            read.add_argument("offset", type=int)
            read.add_argument("length", type=int)
        read.add_argument("output", type=Path)
    phases = sub.add_parser("region-phases")
    phases.add_argument("archive", type=Path)
    phases.add_argument("source", type=Path)
    args = parser.parse_args()
    if args.operation == "configuration":
        print(json.dumps(CONFIGURATION))
    elif args.operation == "constraints":
        print(json.dumps({"granularity": CHUNK_SIZE, "min_input_bytes": 0}))
    elif args.operation == "platform_check":
        platform_check()
    elif args.operation == "runtime_artifacts":
        runtime_artifacts()
    else:
        blosc2 = check_version()
        if args.operation == "runtime_version":
            print(blosc2.__version__)
        elif args.operation == "compress":
            compress(blosc2, args.source, args.archive, args.granularity)
        elif args.operation == "restore":
            restore(blosc2, args.archive, args.output)
        elif args.operation == "region-phases":
            report = verify_phases(
                args.source, lambda: nullcontext(open_frame(blosc2, args.archive)),
                lambda frame, offset, count: frame.get_slice(offset, offset + count) if count else b"",
            )
            report.update(index_source="cframe-embedded", embedded_index_bytes=None)
            print(json.dumps(report))
        elif args.operation == "region":
            region(blosc2, args.archive, args.offset, args.length, args.output)


if __name__ == "__main__":
    main()
