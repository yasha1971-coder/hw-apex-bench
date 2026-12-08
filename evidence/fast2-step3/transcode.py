#!/usr/bin/env python3
"""Transcode the frozen fast 7 parse and independently count misa77 light tokens."""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fast2-step0"))
from count import check, extension


class Stats:
    def __init__(self, original):
        self.original = original
        self.tokens = 0
        self.match_bytes = 0
        self.token_literal_bytes = 0
        self.nonempty_literal_runs = 0
        self.suffix_bytes = 0

    def token(self, literal, match):
        self.tokens += 1
        self.match_bytes += match
        self.token_literal_bytes += literal
        self.nonempty_literal_runs += literal != 0

    def totals(self):
        check(self.match_bytes + self.token_literal_bytes + self.suffix_bytes == self.original, "original byte accounting")
        return vars(self)


def append_uleb(output, value):
    while value >= 128:
        output.append((value & 127) | 128)
        value >>= 7
    output.append(value)


def transcode(data):
    check(data[:12] == b"ACEPX2\0\0\x03\0\0\0", "fast header")
    original, block_size, blocks = struct.unpack_from("<QII", data, 12)
    profile, minimum_match, payload = struct.unpack_from("<IIQ", data, 36)
    check(profile == 1 and minimum_match == 8 and block_size > 0 and 0 < blocks == (original + block_size - 1) // block_size,
          "expected the pinned fast 7 parse")
    offsets = struct.unpack_from(f"<{blocks + 1}Q", data, 68)
    body = 68 + 8 * (blocks + 1)
    check(offsets[0] == 0 and offsets[-1] == payload and body + payload == len(data), "fast index")
    output = bytearray(data[:body])
    output[:8] = b"ACECMP1\0"
    struct.pack_into("<I", output, 40, 4)

    stats = Stats(original)
    distance_counts = [0, 0, 0, 0]
    literal_extra = match_extra = 0
    for block in range(blocks):
        begin, end = body + offsets[block], body + offsets[block + 1]
        check(end - begin >= 12 + 64, "fast block size")
        count, extras, tail = struct.unpack_from("<III", data, begin)
        token_end = begin + 12 + 4 * count
        extent = token_end + extras
        check(extent + tail + 64 <= end, "block extents")
        cursor = token_end
        commands = bytearray()
        last_distance = 0
        decoded = literal_total = 0
        for word, in struct.iter_unpack("<I", memoryview(data)[begin + 12:token_end]):
            literal = word & 63
            match_code = (word >> 6) & 63
            dist = (word >> 12) + 64
            if literal == 63:
                addition, cursor = extension(data, cursor, extent)
                literal += addition
            match = match_code + minimum_match
            if match_code == 63:
                addition, cursor = extension(data, cursor, extent)
                match = 65 + addition
            check(dist <= decoded + literal and match >= 4, "fast token coordinates")
            stats.token(literal, match)
            literal_total += literal
            decoded += literal + match

            offset = dist - 1
            width = 0 if last_distance == dist else max(1, (offset.bit_length() + 7) // 8)
            last_distance = dist
            check(width <= 3, "compact distance width")
            distance_counts[width] += 1
            commands.append(min(literal, 7) | (min(match - 4, 7) << 3) | (width << 6))
            if width:
                commands.extend(offset.to_bytes(width, "little"))
            if literal >= 7:
                mark = len(commands)
                append_uleb(commands, literal - 7)
                literal_extra += len(commands) - mark
            if match >= 11:
                mark = len(commands)
                append_uleb(commands, match - 11)
                match_extra += len(commands) - mark

        check(cursor == extent and literal_total + tail == end - 64 - extent, "fast token spans")
        check(decoded + tail == min(block_size, original - block * block_size), "fast reconstruction length")
        stats.suffix_bytes += tail
        struct.pack_into("<Q", output, 68 + 8 * block, len(output) - body)
        output.extend(struct.pack("<III", count, len(commands), tail))
        output.extend(commands)
        output.extend(memoryview(data)[extent:end])

    struct.pack_into("<Q", output, 68 + 8 * blocks, len(output) - body)
    struct.pack_into("<Q", output, 44, len(output) - body)
    distances = sum(width * count for width, count in enumerate(distance_counts))
    fixed = body + blocks * (12 + 64)
    summary = {**stats.totals(), "distance_counts": distance_counts, "distance_bytes": distances,
               "literal_extra": literal_extra, "match_extra": match_extra, "fixed": fixed, "blocks": blocks,
               "stock_bytes": len(data), "compact_bytes": len(output)}
    check(fixed + stats.tokens + stats.token_literal_bytes + stats.suffix_bytes + distances + literal_extra + match_extra == len(output),
          "compact byte accounting")
    return output, summary


def inspect_misa(data, source):
    check(len(data) >= 16, "misa77 header")
    original, suffix = struct.unpack_from("<QQ", data)
    check(original == len(source) and 32 <= suffix <= min(original, len(data) - 16), "misa77 light header")
    decoded = bytearray(original)
    stats = Stats(original)
    stats.suffix_bytes = suffix
    control, literal, out = 16, len(data) - suffix, 0
    while control < literal:
        check(literal - control >= 3, "misa77 token size")
        token = data[control]
        distance = int.from_bytes(data[control + 1: control + 3], "little") + 33
        control += 3
        ll, match = token >> 5, (token & 31) + 3
        if ll == 7:
            addition, control = extension(data, control, literal)
            ll += addition
        check(4 <= match <= 32 and ll <= literal - control and out + ll + match <= original - suffix,
              "misa77 token extents")
        literal -= ll
        decoded[out:out + ll] = data[literal:literal + ll]
        out += ll
        check(distance <= out, "misa77 match position")
        decoded[out:out + match] = decoded[out - distance:out - distance + match]
        out += match
        stats.token(ll, match)
    check(control == literal and out == original - suffix, "misa77 terminal extents")
    decoded[out:] = data[-suffix:]
    check(decoded == source, "independent misa77 output mismatch")
    return {**stats.totals(), "stored_bytes": len(data), "independent_reconstruction": "byte-equal"}


def main():
    parser = argparse.ArgumentParser()
    for name in ("input", "fast7", "misa77", "compact"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    source, fast7, misa77 = (path.read_bytes() for path in (args.input, args.fast7, args.misa77))
    hashes = [hashlib.sha256(data).hexdigest() for data in (source, fast7, misa77)]
    check(hashes == ["a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2",
                     "deb9db8652e1ad231be9823b14548723c32203ad60760695068abc1b0c582930",
                     "b2e03ec05e20875dd34eae8a577a2e23ade293a523ab3da45561664fda6f1c8e"], "input SHA-256")
    compact, fast_stats = transcode(fast7)
    check(len(compact) == 89_205_586, "must reproduce the step 0 byte count")
    misa_stats = inspect_misa(misa77, source)
    args.compact.write_bytes(compact)
    print(json.dumps({"source_sha256": hashes[0], "fast7_sha256": hashes[1], "misa77_sha256": hashes[2],
                      "compact_sha256": hashlib.sha256(compact).hexdigest(), "fast7": fast_stats, "misa77_3": misa_stats},
                     sort_keys=True))


if __name__ == "__main__":
    main()
