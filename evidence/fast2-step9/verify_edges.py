"""Verify the short-vector path around its group and block boundaries."""

from itertools import product
from pathlib import Path
import struct
import subprocess
import sys


def fixture(header, literal_length, match_length, tail, count):
    words, literals, extensions, decoded = bytearray(), bytearray(), bytearray(), bytearray()
    for index in range(count):
        ll = literal_length if index else 64
        raw = bytes((243 * i + index) & 255 for i in range(ll))
        literals.extend(raw)
        decoded.extend(raw)
        words.extend(struct.pack("<I", min(ll, 63) | ((match_length - 5) << 6)))
        if ll >= 63:
            extensions.extend(bytes((255,)) * ((ll - 63) // 255))
            extensions.append((ll - 63) % 255)
        for _ in range(match_length):
            decoded.append(decoded[-64])
    literals.extend(bytes((129,)) * tail)
    decoded.extend(bytes((129,)) * tail)
    block = struct.pack("<III", count, len(extensions), tail) + words + extensions + literals + bytes(64)
    prefix = bytearray(header)
    struct.pack_into("<QII", prefix, 12, len(decoded), 1 << 20, 1)
    struct.pack_into("<Q", prefix, 44, len(block))
    return decoded, prefix + struct.pack("<QQ", 0, len(block)) + block


def verify(bench, cap, work):
    with cap.open("rb") as stream:
        header = stream.read(68)
    raw, archive = (work / name for name in ("boundary.bin", "boundary.axf"))
    count = 0
    for ll, ml, tail, tokens in product((0, 1, 15, 16, 17, 63), (5, 32, 33), (0, 31, 32), (5, 13)):
        expected, encoded = fixture(header, ll, ml, tail, tokens)
        raw.write_bytes(expected)
        archive.write_bytes(encoded)
        for point in ("stock", "wide"):
            subprocess.run([bench, "measure", raw, archive, point, "0"], stdout=subprocess.DEVNULL, check=True)
        count += 1
    expected, encoded = fixture(header, 16, 32, 31, 13)
    raw.write_bytes(expected)
    mutations = ((0, 0x80), (92, 0x80), (101, 0x80))
    damage = []
    for offset, mask in mutations:
        altered = bytearray(encoded)
        altered[offset] ^= mask
        damage.append(altered)
    for corrupted in [*damage, encoded[:-1]]:
        archive.write_bytes(corrupted)
        result = subprocess.run([bench, "measure", raw, archive, "wide", "0"], capture_output=True)
        if not result.returncode:
            raise RuntimeError("damaged archive accepted")
    print(f"{count} fixtures passed stock and wide decode; {len(damage) + 1} negative controls rejected")


if __name__ == "__main__":
    verify(*map(Path, sys.argv[1:]))
