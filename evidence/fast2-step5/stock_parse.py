#!/usr/bin/env python3
"""Inspect the frozen v3 parse and account for its direct AVX2 hot path."""

import hashlib
import json
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fast2-step0"))
from count import check, extension


FAST7_SHA = "deb9db8652e1ad231be9823b14548723c32203ad60760695068abc1b0c582930"


def blocks(data, expected_minimum=8):
    check(data[:12] == b"ACEPX2\0\0\x03\0\0\0", "expected stock fast v3")
    original, block_size, nblocks = struct.unpack_from("<QII", data, 12)
    profile, minimum, payload = struct.unpack_from("<IIQ", data, 36)
    check(profile == 1 and minimum == expected_minimum and 0 < block_size <= 1 << 20, "fast v3 parameters")
    check(nblocks == (original + block_size - 1) // block_size, "block count")
    offsets = struct.unpack_from(f"<{nblocks + 1}Q", data, 68)
    body = 68 + 8 * (nblocks + 1)
    check(offsets[0] == 0 and offsets[-1] == payload and body + payload == len(data), "block index")
    for block in range(nblocks):
        begin, end = body + offsets[block], body + offsets[block + 1]
        check(end - begin >= 76 and end <= len(data), "block bounds")
        count, extras, tail = struct.unpack_from("<III", data, begin)
        token_end = begin + 12 + count * 4
        extension_end = token_end + extras
        check(extension_end + tail + 64 <= end, "block sections")
        literal_bytes = end - 64 - extension_end
        cursor = token_end
        raw_start = block * block_size
        raw_length = min(block_size, original - raw_start)
        tokens = []
        produced = consumed_literals = 0
        for word, in struct.iter_unpack("<I", memoryview(data)[begin + 12:token_end]):
            ll, code, dist = word & 63, (word >> 6) & 63, (word >> 12) + 64
            escaped = ll == 63 or code == 63
            if ll == 63:
                extra, cursor = extension(data, cursor, extension_end)
                ll += extra
            ml = code + minimum
            if code == 63:
                extra, cursor = extension(data, cursor, extension_end)
                ml = 65 + extra
            check(dist <= produced + ll, "distance before block")
            produced += ll + ml
            consumed_literals += ll
            tokens.append((ll, ml, dist, escaped))
        check(cursor == extension_end and consumed_literals + tail == literal_bytes, "complete stock cursors")
        check(produced + tail == raw_length, "complete output cursor")
        yield raw_start, raw_length, literal_bytes, tokens


def direct_counts(data):
    total = dict(tokens=0, guarded_direct=0, exact=0, literal_extra_copies=0,
                 match_long=0, match_extra_steps=0, distance_lt32=0)
    for _, length, literal_bytes, tokens in blocks(data):
        total["tokens"] += len(tokens)
        total["distance_lt32"] += sum(dist < 32 for _, _, dist, _ in tokens)
        index = out = literal = 0
        while index < len(tokens):
            run = min(len(tokens) - index, (length - out) // 160, (literal_bytes - literal) // 62 + 1)
            for _ in range(run):
                ll, ml, _, escaped = tokens[index]
                if escaped:
                    break
                total["guarded_direct"] += 1
                total["literal_extra_copies"] += ll > 32
                total["match_long"] += ml > 32
                total["match_extra_steps"] += (ml - 1) // 32
                out += ll + ml
                literal += ll
                index += 1
            if index < len(tokens):
                ll, ml, _, _ = tokens[index]
                total["exact"] += 1
                out += ll + ml
                literal += ll
                index += 1
    direct = total["guarded_direct"]
    total["direct_instructions"] = {
        "token_parse": 14 * direct,
        "distance_check": 4 * direct,
        "literal_copy": 8 * direct + 5 * total["literal_extra_copies"],
        "match_copy": 10 * direct + total["match_long"] + 10 * total["match_extra_steps"],
        "loop": 3 * direct,
    }
    return total


if __name__ == "__main__":
    data = Path(sys.argv[1]).read_bytes()
    check(hashlib.sha256(data).hexdigest() == FAST7_SHA, "stock archive SHA-256")
    print(json.dumps(direct_counts(data), sort_keys=True))
