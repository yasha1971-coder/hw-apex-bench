#!/usr/bin/env python3
"""Independent physical-block inventory for the pinned C-Blosc2 v3.10.0 Blizz receipts.

For typesize 2 the decoder validates ordinary layout 1 (shuffle) or 2
(bitshuffle) and rejects ByteDelta+bitshuffle. The exact NF12 tag 40 bypasses
the layout branch. Source: b04e42ed53e432a4cb0834dbb12cd939b030f3f2,
blosc/blizz.h and blosc/blizz.c:1201-1233.
"""
import argparse
import csv
import json
from pathlib import Path
import sys


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def inventory(info, nbytes, actual_block, level):
    """Classify the two-byte typesize subset into disjoint physical block counts."""
    layouts, modes = info["layouts"], info["modes"]
    counters = [info[k] for k in ("blocks", "encoded_blocks", "bytedelta", "raw_blocks",
                                "memcpy_blocks", "run_special_blocks", "chunk_special_blocks")]
    counters.extend(layouts.values())
    counters.extend(modes.values())
    require(all(type(v) is int and v >= 0 for v in counters), "invalid count")
    require(nbytes > 0 and actual_block > 0 and info["blocks"] == (nbytes + actual_block - 1) // actual_block,
            "physical block count differs from header geometry")
    require(set(layouts) == {"none", "shuffle", "bitshuffle"}, "unknown layout")
    require(set(modes) == {"extended_lz", "palette", "sparse", "planes", "separated", "nf12"}, "unknown mode")
    require(layouts["none"] == 0 and info["bytedelta"] <= layouts["shuffle"], "invalid two-byte layout/Delta count")
    require(sum(modes.values()) == info["encoded_blocks"], "mode counts do not sum to encoded blocks")
    require(sum(layouts.values()) + modes["nf12"] == info["encoded_blocks"], "layout/NF12 counts do not sum")
    # These are the level-specific assertions in v3.10.0 bench/bench_blizz.c.
    require(1 <= level <= 9, "invalid level")
    if level <= 4:
        require(modes["extended_lz"] + modes["nf12"] == info["encoded_blocks"], "unsupported low-level representation")
    require(level >= 7 or modes["palette"] == 0, "palette below level 7")
    require(level >= 6 or modes["planes"] == 0, "planes below level 6")
    require(level <= 5 or modes["nf12"] == 0, "NF12 above level 5")
    result = {
        "shuffle_only": layouts["shuffle"] - info["bytedelta"],
        "shuffle_bytedelta": info["bytedelta"],
        "bitshuffle": layouts["bitshuffle"],
        "nf12": modes["nf12"],
        "raw": info["raw_blocks"],
        "memcpy": info["memcpy_blocks"],
        "run_special": info["run_special_blocks"],
        "chunk_special": info["chunk_special_blocks"],
    }
    require(sum(result.values()) == info["blocks"], "exclusive categories do not sum to physical blocks")
    return result


def rows(path, phase):
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        if phase == "grid" and (row.get("phase") != "grid" or row.get("status") != "CLEAN"):
            continue
        if phase == "smoke" and ("phase" in row or not row.get("bench", {}).get("verify_only", False)):
            continue
        bench = row["bench"]
        if bench["typesize"] != 2:
            continue
        for lane in bench["lanes"]:
            if lane["blizz"] is None:
                continue
            require(lane["byte_equal"] is True and lane["deterministic"] is True, "byte gate failed")
            counts = inventory(lane["blizz"], bench["input_bytes"], lane["actual_block"], bench["clevel"])
            yield {"input_id": row["input_id"], "clevel": bench["clevel"], "mode": lane["mode"],
                   "actual_block": lane["actual_block"], "blocks": lane["blizz"]["blocks"],
                   **counts, "shuffle_bytedelta_majority": 2 * counts["shuffle_bytedelta"] > lane["blizz"]["blocks"],
                   "source_line": line_no}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("receipt", type=Path)
    p.add_argument("--phase", choices=("grid", "smoke"), default="grid")
    args = p.parse_args()
    result = list(rows(args.receipt, args.phase))
    require(bool(result), "no matching Blizz records")
    writer = csv.DictWriter(sys.stdout, fieldnames=list(result[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(result)


if __name__ == "__main__":
    main()
