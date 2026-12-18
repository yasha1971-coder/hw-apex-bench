#!/usr/bin/env python3
"""Verify the exact CPU/GPU shared ACEPX2 archive grid before GPU timing."""

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile


INPUTS = {
    "chr1": (253935557, "04ee6db2e94ccc4daddc168453189d8c17a01454ba67ac0443a73a0401408ee0"),
    "fastq": (1339040170, "4904f5398e602a1e7fb0f9490897f7dc2bbf36d4faf045e33dd8d0770284cf60"),
}
BLOCKS = {"1m": 1048576, "64k": 65536, "16k": 16384}
HEADER = struct.Struct("<8sIQII8sQQQQ")
U64 = struct.Struct("<Q")
MASK48 = (1 << 48) - 1
MASK60 = (1 << 60) - 1
STREAMS = ("lit", "off", "len", "cmd")
COPY_CHUNK = 4 << 20


def require(condition, message):
    if not condition:
        raise ValueError(message)


def file_sha(path):
    with path.open("rb") as source:
        digest = hashlib.sha256()
        for data in iter(lambda: source.read(COPY_CHUNK), b""):
            digest.update(data)
    return digest.hexdigest()


def read_exact(handle, position, size, end):
    require(position + size <= end, "stream table extends beyond its declared size")
    handle.seek(position)
    data = handle.read(size)
    require(len(data) == size, "truncated archive")
    return data


def token_stream(handle, start, end):
    if end == start:
        return {"decoded_bytes": 0, "chunk_bytes": None, "chunks": {}}
    word, = U64.unpack(read_exact(handle, start, 8, end))
    require(not (word >> 63), "reserved token stream flag")
    decoded = word & MASK48
    chunk = ((word >> 48) & 0x7FFF) * 4096
    require(chunk > 0, "new archive is missing explicit token chunk size")
    count = (decoded + chunk - 1) // chunk
    table = read_exact(handle, start + 8, 8 * count, end)
    position = start + 8 + len(table)
    kinds = Counter()
    for index, (entry,) in enumerate(struct.iter_unpack("<Q", table)):
        raw = bool(entry & (1 << 63))
        rans = bool(entry & (1 << 62))
        require(not (raw and rans) and not (entry & (((1 << 14) - 1) << 48)),
                "reserved token chunk flags")
        kind = "raw" if raw else "rans" if rans else "zstd"
        size = min(chunk, decoded - index * chunk) if raw else entry & MASK48
        require(size > 0 and position + size <= end, "invalid token chunk size")
        kinds[kind] += 1
        position += size
    require(position == end, "token stream contains unaccounted bytes")
    return {"decoded_bytes": decoded, "chunk_bytes": chunk, "chunks": dict(kinds)}


def literal_stream(handle, start, end):
    if end == start:
        return {"decoded_bytes": 0, "chunk_bytes": None, "chunks": {}}
    word, = U64.unpack(read_exact(handle, start, 8, end))
    require(not (word >> 63), "reserved literal stream flag")
    if not word & (1 << 62):
        return token_stream(handle, start, end)
    chunked = bool(word & (1 << 61))
    tagged = bool(word & (1 << 60))
    require(chunked or not tagged, "tagged legacy literal stream")
    decoded = word & MASK60
    if chunked:
        chunk, = U64.unpack(read_exact(handle, start + 8, 8, end))
        require(chunk >= 65536 and chunk % 4096 == 0, "invalid literal chunk size")
        count = (decoded + chunk - 1) // chunk
        table_start = start + 16
    else:
        chunk = (decoded + 3) // 4
        count = 4
        table_start = start + 8
    table = read_exact(handle, table_start, 8 * count, end)
    position = table_start + len(table)
    kinds = Counter()
    for index, (size,) in enumerate(struct.iter_unpack("<Q", table)):
        require(position + size <= end, "literal chunk extends beyond its stream")
        raw = max(0, min(chunk, decoded - index * chunk))
        if raw:
            require(size > 0, "nonempty literal chunk has no storage")
            if tagged:
                mode = read_exact(handle, position, 1, end)[0]
                require(mode in (0, 1, 2, 3), "unrecognized literal mode")
                kinds[f"mode{mode}"] += 1
            else:
                kinds["zstd"] += 1
        else:
            # The legacy four-way writer can emit a zstd frame for an empty
            # final partition. The CPU decode below verifies its validity.
            require(not chunked, "empty fixed-size literal chunk")
            if size:
                kinds["zstd"] += 1
        position += size
    require(position == end, "literal stream contains unaccounted bytes")
    return {"decoded_bytes": decoded, "chunk_bytes": chunk, "chunks": dict(kinds)}


def archive_metadata(archive, raw_size, block, profile):
    total = archive.stat().st_size
    with archive.open("rb") as source:
        magic, version, original, block_size, blocks, xxh, *sizes = HEADER.unpack(
            read_exact(source, 0, HEADER.size, total)
        )
        require(magic == b"ACEPX2\0\0" and version == 2, f"{archive.name}: expected ACEPX2 v2")
        require(original == raw_size, f"{archive.name}: incorrect uncompressed size")
        require(block_size == block and blocks == (raw_size + block - 1) // block,
                f"{archive.name}: incorrect block geometry")
        metadata_size = HEADER.size + 64 * blocks
        require(metadata_size + sum(sizes) == total, f"{archive.name}: incorrect archive size accounting")
        position = metadata_size
        streams = {}
        for stream, size in zip(STREAMS, sizes):
            parse = literal_stream if stream == "lit" else token_stream
            streams[stream] = parse(source, position, position + size)
            streams[stream]["stored_bytes"] = size
            position += size
    literal_kinds = set(streams["lit"]["chunks"])
    token_kinds = set().union(*(streams[name]["chunks"] for name in STREAMS[1:]))
    if profile == "open":
        require(literal_kinds and literal_kinds <= {"mode2", "mode3"} and token_kinds <= {"raw", "rans"},
                f"{archive.name}: the open profile was not actually written")
    else:
        require(literal_kinds and literal_kinds <= {"mode0", "mode1", "raw", "zstd"} and
                token_kinds <= {"raw", "zstd"},
                f"{archive.name}: the default zstd profile was not actually written")
    if block < BLOCKS["1m"]:
        require(streams["lit"]["chunk_bytes"] == 65536, f"{archive.name}: wrong literal chunk size")
        for name in STREAMS[1:]:
            if streams[name]["decoded_bytes"]:
                require(streams[name]["chunk_bytes"] == 4096, f"{archive.name}: wrong token chunk size")
    return {
        "archive_bytes": total,
        "archive_sha256": file_sha(archive),
        "format_version": version,
        "block_bytes": block_size,
        "blocks": blocks,
        "archive_metadata_bytes": metadata_size,
        "payload_bytes": sum(sizes),
        "header_xxh3_le_hex": xxh.hex(),
        "streams": streams,
    }


def compare_output(raw, restored):
    require(raw.stat().st_size == restored.stat().st_size, "decoded length mismatch")
    digest = hashlib.sha256()
    with raw.open("rb") as expected, restored.open("rb") as got:
        for data in iter(lambda: got.read(COPY_CHUNK), b""):
            require(data == expected.read(len(data)), "decoded bytes differ from input")
            digest.update(data)
        require(not expected.read(1), "decoded data is truncated")
    return digest.hexdigest()


def decode(ace, archive, raw, expected_sha, scratch):
    restored = scratch / "restored.bin"
    try:
        subprocess.run(
            [str(ace), "d", "--threads", "1", "--in", str(archive), "--out", str(restored)],
            env={"PATH": os.environ.get("PATH", os.defpath), "LC_ALL": "C"},
            stdout=subprocess.DEVNULL,
            check=True,
        )
        output_sha = compare_output(raw, restored)
        require(output_sha == expected_sha, f"{archive.name}: decoded SHA-256 mismatch")
        return {"output_bytes": restored.stat().st_size, "output_sha256": output_sha, "byte_equal": True}
    finally:
        if restored.exists():
            restored.unlink()


def run(args):
    ace = args.ace.resolve(strict=True)
    archives = args.archives.resolve(strict=True)
    sources = {"chr1": args.chr1.resolve(strict=True)}
    if args.smoke:
        require(args.fastq is None, "--smoke uses one synthetic fixture named chr1")
        require(sources["chr1"].stat().st_size > BLOCKS["1m"], "--smoke fixture must exceed one MiB")
    else:
        require(args.fastq is not None, "FASTQ is mandatory in the full grid")
        sources["fastq"] = args.fastq.resolve(strict=True)

    def emit(receipt, row):
        print(json.dumps(row, sort_keys=True), file=receipt, flush=True)

    input_rows = []
    for corpus, raw in sources.items():
        size = raw.stat().st_size
        digest = file_sha(raw)
        if not args.smoke:
            require((size, digest) == INPUTS[corpus], f"{corpus}: registered input size or SHA-256 mismatch")
        input_rows.append({"type": "input", "corpus": corpus, "input_bytes": size, "input_sha256": digest})

    wanted = [(row, profile, label, size) for row in input_rows
              for profile in ("zstd", "open") for label, size in BLOCKS.items()]
    ace_sha = file_sha(ace)
    if args.verify_only:
        rows = [json.loads(line) for line in args.output.read_text(encoding="utf-8").splitlines()]
        require(rows[0] == {"type": "passport", "smoke": args.smoke, "ace_sha256": ace_sha},
                "CPU validation passport changed")
        require([row for row in rows if row["type"] == "input"] == input_rows, "input identity changed")
        require(rows[-1] == {"type": "complete", "archives": len(wanted)}, "incomplete CPU validation receipt")
        recorded = [row for row in rows if row["type"] == "archive"]
        require(len(recorded) == len(wanted), "wrong number of validated archives")
        for old, (input_row, profile, label, block) in zip(recorded, wanted):
            corpus = input_row["corpus"]
            archive = archives / f"{corpus}.{profile}_{label}.aet"
            current = archive_metadata(archive, input_row["input_bytes"], block, profile)
            expected = {
                **input_row, "type": "archive", "profile": profile, "variant": f"{profile}_{label}",
                "archive": archive.name, **current, "output_bytes": input_row["input_bytes"],
                "output_sha256": input_row["input_sha256"], "byte_equal": True,
            }
            require(old == expected, f"{archive.name}: CPU/GPU archive identity changed")
        print(f"PASS: {len(wanted)} archive SHA-256 identities unchanged")
        return

    with args.output.open("x", encoding="utf-8") as receipt, tempfile.TemporaryDirectory(
        prefix="cpu-validation-", dir=archives
    ) as temporary:
        emit(receipt, {"type": "passport", "smoke": args.smoke, "ace_sha256": ace_sha})
        for row in input_rows:
            emit(receipt, row)
        for input_row, profile, label, block in wanted:
            corpus = input_row["corpus"]
            archive = archives / f"{corpus}.{profile}_{label}.aet"
            before = archive_metadata(archive, input_row["input_bytes"], block, profile)
            decoded = decode(ace, archive, sources[corpus], input_row["input_sha256"], Path(temporary))
            emit(receipt, {**input_row, "type": "archive", "profile": profile, "variant": f"{profile}_{label}",
                           "archive": archive.name, **before, **decoded})
        emit(receipt, {"type": "complete", "archives": len(wanted)})
    print(f"PASS: {len(wanted)} archives restored byte-for-byte by the CPU")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ace", type=Path, required=True)
    parser.add_argument("--chr1", type=Path, required=True)
    parser.add_argument("--fastq", type=Path)
    parser.add_argument("--archives", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--verify-only", action="store_true")
    run(parser.parse_args())


if __name__ == "__main__":
    main()
