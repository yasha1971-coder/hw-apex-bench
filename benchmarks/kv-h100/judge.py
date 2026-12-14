"""Check repeated GPU measurements without dropping any rows."""

import argparse
import json
import math
from pathlib import Path
import re
import statistics


AA_LIMIT = 5.0
CODECS = {"dietgpu-ANS", "nvcomp-ANS", "nvcomp-Zstd"}
ROW = re.compile(
    r"ROW (\S+) ratio ([0-9.]+) enc_GBs ([0-9.]+) [0-9.]+"
    r" dec_GBs ([0-9.]+) [0-9.]+ exact ([01])"
)


def drift(first, second):
    if not all(math.isfinite(value) and value > 0 for value in (first, second)):
        raise ValueError("A/A requires positive finite measurements")
    return abs(first - second) / statistics.mean((first, second)) * 100


def entropy_log(path):
    rows = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        match = ROW.fullmatch(line)
        if not match:
            continue
        codec, ratio, encode, decode, exact = match.groups()
        if codec in rows or exact != "1":
            raise ValueError(f"{path.name}: repeated codec or failed exact check")
        rows[codec] = tuple(map(float, (ratio, encode, decode)))
    if set(rows) != CODECS:
        raise ValueError(f"{path.name}: incomplete codec set")
    return rows


def judge(results):
    checks = {}
    for name in ("enwik8_4k", "code_16k"):
        for layout in ("bf16split", "fp8"):
            first, second = (
                entropy_log(results / f"{name}.{repeat}.{layout}.log")
                for repeat in (1, 2)
            )
            for codec in sorted(CODECS):
                ratio_a, enc_a, dec_a = first[codec]
                ratio_b, enc_b, dec_b = second[codec]
                if ratio_a != ratio_b:
                    raise ValueError(f"{name}/{layout}/{codec}: reported ratio changed")
                checks[f"{name}/{layout}/{codec}/enc"] = drift(enc_a, enc_b)
                checks[f"{name}/{layout}/{codec}/dec"] = drift(dec_a, dec_b)
    for name, block in (
        ("enwik8_4k", "1MiB"), ("code_16k", "1MiB"),
        ("code_16k-x5", "1MiB"), ("enwik8_4k", "16KiB"),
    ):
        path = results / f"{name}.{block}.aceapex.jsonl"
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        samples = {row["path"]: row for row in rows if "a_ms" in row}
        expected = {"whole-resident", "whole-pinned-h2d", "whole-range-resident", "whole-range16k-resident"}
        if set(samples) != expected or any(not row["byte_equal"] for row in samples.values()):
            raise ValueError(f"{path.name}: missing or inexact whole/range sample")
        for path_name, row in samples.items():
            checks[f"{name}/{block}/{path_name}"] = drift(
                statistics.median(row["a_ms"]), statistics.median(row["b_ms"])
            )
    rejected = {name: value for name, value in checks.items() if value > AA_LIMIT}
    return {"aa_limit_pct": AA_LIMIT, "aa_pct": checks, "unqualified": rejected}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    args = parser.parse_args()
    report = judge(args.results)
    print(json.dumps(report, indent=2))
    return 1 if report["unqualified"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
