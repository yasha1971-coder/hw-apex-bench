#!/usr/bin/env python3
"""Check one unmodified gpu_bsum_test.cu (912ee4d) log beside NAME.aet.

Run as python3 validate.py NAME LOG. Record R=31 in the launcher: neither R
nor the raw observations are printed by this driver.
"""
import json
import re
import struct
import sys
from pathlib import Path


# Input byte counts and XXH3-64 from the byte-verified XXHGPU reference run.
INPUTS = {"chr1": (253935557, 0x6717FFebD3C5A5E2),
          "silesia": (211947520, 0xAE64365AB6A96975)}
MODES = {"digests": "block digests (flags 0)", "header": "header XXH3 (VERIFY)",
         "unchecked": "no check", "no_trailer": "no trailer, flags 0"}
MS = r"([0-9]{1,10}\.[0-9]{3})"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def archive_info(name, archive):
    corpus, _, profile = name.partition(".")
    require(corpus in INPUTS and profile in ("ra", "ra-gpu"), "invalid NAME")
    original, xxh = INPUTS[corpus]
    blocks = (original + 65535) // 65536
    header = struct.unpack("<8sIQIIQ4Q", archive.read(68))
    require(header[:6] == (b"ACEPX2\0\0", 2, original, 65536, blocks, xxh),
            "unexpected archive header or input")
    offset = 68 + 64 * blocks + sum(header[6:])
    trailer = 24 + 8 * blocks
    size = archive.seek(0, 2)
    require(size == offset + trailer, "wrong archive length")
    archive.seek(offset)
    require(archive.read(16) == struct.pack("<8sII", b"AXBSUM01", blocks, 0),
            "wrong trailer marker, count or reserved field")
    return dict(name=name, original_bytes=original, archive_bytes=size,
                trailer_bytes=trailer, blocks=blocks, block_bytes=65536)


def validate(info, text):
    name = info["name"]
    gpu_profile = name.endswith(".ra-gpu")
    lines = text.splitlines()
    errors = [s for s in lines if s.startswith("NOT AS EXPECTED: ")]
    rows = [s for s in lines if not s.startswith("NOT AS EXPECTED: ")]
    require(len(rows) == 12, f"expected 12 log records, got {len(rows)}")

    def fields(i, pattern):
        match = re.fullmatch(pattern, rows[i])
        require(match, f"invalid log record {i+1}: {rows[i][:200]}")
        return match.groups()

    headline = (" | {name}.aet | original {original_bytes}, archive {archive_bytes} "
                "(trailer {trailer_bytes}), {blocks} blocks of {block_bytes}").format(**info)
    gpu, = fields(0, r"(NVIDIA H100(?: [A-Za-z0-9-]+)*)" + re.escape(headline))
    require("MIG" not in gpu, "MIG partition")
    count, warm = map(int, fields(1, r"warm-up ([0-9]+) decodes, ([0-9]+) ms"))
    require(count >= 20 and warm >= 1000, "short warm-up")
    us, aa = {}, {}
    for i, (key, label) in enumerate(MODES.items(), 2):
        elapsed, drift = fields(i, "TIME " + re.escape(label) + " +" + MS
                                + r" ms  A/A ([0-9]{1,12}\.[0-9]{2}) %")
        us[key] = int(elapsed.replace(".", ""))
        aa[key] = float(drift)
        require(us[key] > 0, f"nonpositive {key} time")

    ratio, header_cost, digest_cost = fields(
        6, "RATIO checked decode, header XXH3 / digests: x" + MS
        + r" \| the check alone: (-?[0-9]{1,10}\.[0-9]{3}) -> (-?[0-9]{1,10}\.[0-9]{3}) ms")
    # Each time and the ratio were independently rounded to three decimals.
    h, d, u = us["header"], us["digests"], us["unchecked"]
    r = int(ratio.replace(".", ""))
    require(r > 0 and (2*r - 1)*(2*d - 1) <= 2000*(2*h + 1)
            and (2*r + 1)*(2*d + 1) >= 2000*(2*h - 1), "inconsistent ratio")
    for cost, expected in ((header_cost, h-u), (digest_cost, d-u)):
        require(abs(int(cost.replace(".", "")) - expected) <= 1, "inconsistent check cost")

    ranges = int(fields(7, r"ranges right ([0-9]+)/50")[0])
    require(rows[8] == ("windows: run" if gpu_profile else "windows: not this profile (zstd frames)"),
            "unexpected windows path")
    caught = int(fields(9, r"wrong digests refused ([0-9]+)/12 \(whole, range, windows, "
                           r"plan of blocks; first, middle, last block\)")[0])
    # For --ra, the uncalled windows path contributes one hardcoded HASH per block.
    skipped = 0 if gpu_profile else 3
    require(skipped <= caught <= 12, "invalid digest count")
    flips, refused, intact, silent = map(int, fields(
        10, r"([0-9]+) stream bytes changed on the device: refused ([0-9]+), "
            r"output intact ([0-9]+), SILENT ([0-9]+)"))
    require(flips == (200 if gpu_profile else 0) and flips == refused + intact + silent,
            "wrong number of stream mutations")
    status, bad = fields(11, r"BSUMGPU\t(pass|fail)\tchecks not as expected: ([0-9]+)")
    if status != "pass" or int(bad) != 0:
        errors.append(rows[11])
    if ranges != 50 or caught != 12 or silent:
        errors.append("range, digest or stream control failed")
    return dict(**info, gpu=gpu, warmup_decodes=count, warmup_ms=warm,
                ms={k: v / 1000 for k, v in us.items()}, aa_pct=aa,
                aa_over_5pct=[k for k in aa if aa[k] > 5],
                header_over_digests=float(ratio), header_cost_ms=float(header_cost),
                digest_cost_ms=float(digest_cost),
                chr1_ra_gpu_below_2x=(r < 2000 if name == "chr1.ra-gpu" else None),
                ranges_right=ranges, windows_run=gpu_profile,
                digest_refused=caught-skipped, digest_tested=12-skipped,
                stream_changes=flips, refused=refused, intact=intact, silent=silent,
                ok=not errors, errors=errors)


def main(args):
    try:
        require(len(args) == 2, "usage: python3 validate.py NAME LOG")
        name, log = args
        require(re.fullmatch(r"(chr1|silesia)\.ra(-gpu)?", name), "invalid NAME")
        with Path(name + ".aet").open("rb") as archive:
            info = archive_info(name, archive)
        result = validate(info, Path(log).read_text(encoding="ascii"))
    except (OSError, ValueError, struct.error) as exc:
        result = dict(ok=False, errors=[str(exc)])
    print(json.dumps(result, sort_keys=True, allow_nan=False))
    return int(not result["ok"])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
