#!/usr/bin/env python3
"""Apply cap and coalescing rules to the pinned fast 7 parse and emit stock v3."""

from array import array
import hashlib
import json
from pathlib import Path
import struct
import sys

from stock_parse import FAST7_SHA, blocks, check


SOURCE_SHA = "a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2"
POINTS = {"cap32": (True, False), "merge": (False, True), "both": (True, True)}


def choose_merges(data, budget, minimum=8):
    buckets = [array("I") for _ in range(9)]
    index = 0
    for _, _, _, tokens in blocks(data, minimum):
        for i in range(len(tokens) - 1):
            ll, match, _, _ = tokens[i]
            next_ll = tokens[i + 1][0]
            if 8 <= match <= 16 and 1 <= ll <= 16 and 1 <= next_ll <= 16 and ll + match + next_ll <= 32:
                buckets[match - 8].append(index + i)
        index += len(tokens)

    removed = set()
    extra = 0
    for cost, bucket in enumerate(buckets, 4):
        for position in bucket:
            if extra + cost > budget:
                return removed, extra
            if position - 1 not in removed and position + 1 not in removed:
                removed.add(position)
                extra += cost
    return removed, extra


def extension_bytes(output, value):
    repeats, last = divmod(value, 255)
    output.extend(b"\xff" * repeats)
    output.append(last)


def write_token(control, extensions, ll, ml, dist, minimum=8):
    code = 63 if ml > 64 else ml - minimum
    control.extend(struct.pack("<I", min(ll, 63) | (code << 6) | ((dist - 64) << 12)))
    if ll >= 63:
        extension_bytes(extensions, ll - 63)
    if code == 63:
        extension_bytes(extensions, ml - 65)


def rewrite_block(source, tokens, index, removed, cap, minimum=8):
    control, extensions, literals = bytearray(), bytearray(), bytearray()
    position = pending = maximum_match = 0
    for i, (ll, ml, dist, _) in enumerate(tokens):
        if index + i in removed:
            pending += ll + ml
            continue
        ll += pending
        pending = 0
        literals.extend(source[position:position + ll])
        position += ll + ml
        if cap and ml > 32:
            full, rest = divmod(ml, 32)
            pieces = [32] * full
            if 0 < rest < minimum:
                pieces[-1] -= minimum - rest
                pieces.append(minimum)
            elif rest:
                pieces.append(rest)
            for chunk in pieces:
                write_token(control, extensions, ll, chunk, dist, minimum)
                ll = 0
                maximum_match = max(maximum_match, chunk)
        else:
            write_token(control, extensions, ll, ml, dist, minimum)
            maximum_match = max(maximum_match, ml)

    tail = len(source) - position
    literals.extend(source[position:])
    count = len(control) // 4
    payload = bytearray(struct.pack("<III", count, len(extensions), tail))
    payload.extend(control)
    payload.extend(extensions)
    payload.extend(literals)
    payload.extend(bytes(64))
    return payload, count, maximum_match


def main():
    original_path, archive_path, out = map(Path, sys.argv[1:])
    original, stock = original_path.read_bytes(), archive_path.read_bytes()
    check(hashlib.sha256(original).hexdigest() == SOURCE_SHA, "silesia SHA-256")
    check(hashlib.sha256(stock).hexdigest() == FAST7_SHA, "stock fast 7 SHA-256")
    nblocks = struct.unpack_from("<I", stock, 24)[0]
    overhead = 68 + 8 * (nblocks + 1)
    budget = len(original) * 426 // 1000 - len(stock)
    check(budget >= 0, "stock size above target")
    removed, cost = choose_merges(stock, budget)
    variants = {name: bytearray(stock[:overhead]) for name in POINTS}
    stats = {name: dict(tokens=0, max_match=0) for name in POINTS}
    index = 0
    for block, (begin, length, _, tokens) in enumerate(blocks(stock)):
        source = memoryview(original)[begin:begin + length]
        for name, (cap, merge) in POINTS.items():
            output = variants[name]
            struct.pack_into("<Q", output, 68 + 8 * block, len(output) - overhead)
            payload, count, maximum = rewrite_block(source, tokens, index, removed if merge else (), cap)
            output.extend(payload)
            stats[name]["tokens"] += count
            stats[name]["max_match"] = max(maximum, stats[name]["max_match"])
        index += len(tokens)

    check(len(variants["merge"]) == len(stock) + cost, "merge byte budget tally")
    check(len(variants["both"]) == len(variants["cap32"]) + cost, "combined byte tally")
    for name, output in variants.items():
        if POINTS[name][0]:
            check(stats[name]["max_match"] <= 32, "match cap")
        payload = len(output) - overhead
        struct.pack_into("<Q", output, 44, payload)
        struct.pack_into("<Q", output, 68 + 8 * nblocks, payload)
        (out / f"silesia-{name}").write_bytes(output)
        stats[name].update(bytes=len(output), sha256=hashlib.sha256(output).hexdigest())
    print(json.dumps({"stock_bytes": len(stock), "stock_tokens": index, "merge_budget": budget,
                      "merge_added_bytes": cost, "merged_matches": len(removed), "variants": stats}, sort_keys=True))


if __name__ == "__main__":
    main()
