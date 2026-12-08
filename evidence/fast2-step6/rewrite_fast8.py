#!/usr/bin/env python3
"""Apply the step 5 capped/merged parse to a frozen fast 8 archive."""

import hashlib
import json
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fast2-step5"))
from reparse import SOURCE_SHA, blocks, check, choose_merges, rewrite_block


FAST8_SHA = "11da37c0360053829c6fa8531e104ec5225d006f0b36c72b022ec296a9d865ec"
MINIMUM = 5


def main():
    args = sys.argv[1:]
    cap_only = args[:1] == ["--cap-only"]
    source_path, stock_path, output_path = map(Path, args[int(cap_only):])
    source, stock = source_path.read_bytes(), stock_path.read_bytes()
    check(hashlib.sha256(source).hexdigest() == SOURCE_SHA, "silesia SHA-256")
    check(hashlib.sha256(stock).hexdigest() == FAST8_SHA, "stock fast 8 SHA-256")
    nblocks = struct.unpack_from("<I", stock, 24)[0]
    overhead = 68 + 8 * (nblocks + 1)
    ceiling = len(source) * 426 // 1000
    budget = ceiling - len(stock)
    removed, cost = ((), 0) if cap_only else choose_merges(stock, budget, MINIMUM)

    output = bytearray(stock[:overhead])
    stock_tokens = total_tokens = maximum = 0
    for i, (begin, length, _, tokens) in enumerate(blocks(stock, MINIMUM)):
        struct.pack_into("<Q", output, 68 + 8 * i, len(output) - overhead)
        payload, count, block_maximum = rewrite_block(
            memoryview(source)[begin:begin + length], tokens, stock_tokens, removed, True, MINIMUM
        )
        output.extend(payload)
        stock_tokens += len(tokens)
        total_tokens += count
        maximum = max(maximum, block_maximum)
    check(maximum <= 32, "match cap")
    payload_size = len(output) - overhead
    struct.pack_into("<Q", output, 44, payload_size)
    struct.pack_into("<Q", output, 68 + 8 * nblocks, payload_size)
    output_path.write_bytes(output)
    print(json.dumps({
        "stock_bytes": len(stock), "stock_tokens": stock_tokens, "ceiling_bytes": ceiling,
        "merge_budget": budget, "merge_added_bytes": cost, "merged_matches": len(removed),
        "stored_bytes": len(output), "tokens": total_tokens, "max_match": maximum,
        "sha256": hashlib.sha256(output).hexdigest(),
    }, sort_keys=True))


if __name__ == "__main__":
    main()
