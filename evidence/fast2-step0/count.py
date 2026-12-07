#!/usr/bin/env python3
"""Count an alternate token representation on the frozen parse and check input pins."""

import argparse
import hashlib
import json
import struct
from pathlib import Path


SILESIA_SHA = "a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def verify_inputs(silesia, dev, lock):
    silesia_hash = hashlib.sha256()
    with silesia.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            silesia_hash.update(chunk)
    silesia_sha = silesia_hash.hexdigest()
    check(silesia_sha == SILESIA_SHA and silesia.stat().st_size == 211947520, "silesia identity")
    manifest = json.loads(lock.read_text())
    check(manifest["ordered_total_bytes"] == dev.stat().st_size == 41943040, "DEV-2 length")
    check(len(manifest["pieces"]) == 7, "DEV-2 piece count")
    dev_hash = hashlib.sha256()
    with dev.open("rb") as stream:
        for piece in manifest["pieces"]:
            data = stream.read(piece["bytes"])
            check(hashlib.sha256(data).hexdigest() == piece["sha256"], piece["name"])
            dev_hash.update(data)
        check(not stream.read(1), "DEV-2 trailing data")
    return {"silesia_sha256": silesia_sha, "dev2_sha256": dev_hash.hexdigest(), "dev2_pieces": manifest["pieces"]}


def extension(data, begin, end):
    value = 0
    for index in range(begin, end):
        value += data[index]
        if data[index] != 255:
            return value, index + 1
    raise ValueError("unterminated length extension")


def uleb_bytes(value):
    return max(1, (value.bit_length() + 6) // 7)


def totals(path):
    data = path.read_bytes()
    check(data[:12] == b"ACEPX2\0\0\x03\0\0\0", "fast header")
    original, block_size, blocks = struct.unpack_from("<QII", data, 12)
    profile, minimum_match, payload = struct.unpack_from("<IIQ", data, 36)
    offsets = struct.unpack_from(f"<{blocks + 1}Q", data, 68)
    fixed = 68 + 8 * (blocks + 1)
    check(profile == 1 and offsets[0] == 0 and offsets[-1] == payload, "fast index")
    check(len(data) == fixed + payload and (original + block_size - 1) // block_size == blocks, "archive length")
    body = fixed
    fixed += blocks * (12 + 64)
    total_tokens = literal_extra = match_extra = literal_bytes = original_extensions = match_bytes = 0
    distance_counts = [0, 0, 0, 0]
    for block in range(blocks):
        start, end = body + offsets[block], body + offsets[block + 1]
        token_count, extensions, tail = struct.unpack_from("<III", data, start)
        token_end = start + 12 + 4 * token_count
        cursor = token_end
        extension_end = cursor + extensions
        payload_literals = end - 64 - extension_end
        check(payload_literals >= tail, f"block {block}: truncated literals")
        previous_distance = None
        decoded = consumed_literals = 0
        for token, in struct.iter_unpack("<I", memoryview(data)[start + 12:token_end]):
            literal_length = token & 63
            match_code = (token >> 6) & 63
            distance = (token >> 12) + 64
            if literal_length == 63:
                length, cursor = extension(data, cursor, extension_end)
                literal_length += length
            match_length = match_code + minimum_match
            if match_code == 63:
                length, cursor = extension(data, cursor, extension_end)
                match_length = 65 + length
            check(distance <= decoded + literal_length and match_length >= 4, f"block {block}: invalid match")
            consumed_literals += literal_length
            decoded += literal_length + match_length
            match_bytes += match_length
            if literal_length >= 7:
                literal_extra += uleb_bytes(literal_length - 7)
            if match_length >= 11:
                match_extra += uleb_bytes(match_length - 11)
            width = 0 if distance == previous_distance else max(1, ((distance - 1).bit_length() + 7) // 8)
            check(width <= 3, "distance width")
            distance_counts[width] += 1
            previous_distance = distance
        check(consumed_literals + tail == payload_literals, f"block {block}: literal count")
        check(decoded + tail == min(block_size, original - block * block_size), f"block {block}: decoded length")
        check(cursor == extension_end, f"block {block}: unused extensions")
        total_tokens += token_count
        literal_bytes += payload_literals
        original_extensions += extensions
    check(fixed + literal_bytes + original_extensions + 4 * total_tokens == len(data), "stock byte accounting")
    check(literal_bytes + match_bytes == original, "original byte accounting")
    distances = sum(width * count for width, count in enumerate(distance_counts))
    floor = fixed + literal_bytes + total_tokens + distances
    return dict(original=original, stock=len(data), sha256=hashlib.sha256(data).hexdigest(), block_size=block_size,
                blocks=blocks, minimum_match=minimum_match, fixed=fixed, literals=literal_bytes, tokens=total_tokens,
                distance_counts=distance_counts, distance_bytes=distances, original_extensions=original_extensions,
                literal_extra=literal_extra, match_extra=match_extra, lower_bound=floor,
                compact=floor + literal_extra + match_extra)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check-inputs", nargs=3, type=Path, metavar=("SILESIA", "DEV2", "LOCK"))
    parser.add_argument("archives", nargs="*", type=Path)
    arguments = parser.parse_args()
    if arguments.check_inputs:
        print(json.dumps(verify_inputs(*arguments.check_inputs), sort_keys=True))
    for archive in arguments.archives:
        print(json.dumps({"archive": archive.name, **totals(archive)}, sort_keys=True))
