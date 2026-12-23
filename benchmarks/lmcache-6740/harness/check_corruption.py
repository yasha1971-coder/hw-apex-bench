"""Probe one deterministic bit corruption in every seeded filesystem record."""

import argparse
import hashlib
import json
from pathlib import Path

import zstandard

from seed_transcode import MemoryBytes
from serde_codec import ACE_LENGTH, AceSerde, ByteSplitZstd, ZSTD_HEADER, read_bytes


def flipped(data, offset):
    result = bytearray(data)
    result[offset] ^= 1
    return bytes(result)


def check(seed, library):
    manifest_path = seed / "seed-manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    zstd, ace = ByteSplitZstd(), AceSerde(library)
    counts = dict.fromkeys(("raw", "zstd", "aceapex"), 0)
    for record in manifest["files"]:
        name, raw = record["name"], record["raw"]
        plain = (seed / "raw" / name).read_bytes()
        damaged = flipped(plain, len(plain) // 2)
        if hashlib.sha256(damaged).hexdigest() == raw["sha256"]:
            raise RuntimeError(f"Raw live SHA would accept changed contents: {name}")
        counts["raw"] += 1

        stored = (seed / "zstd" / name).read_bytes()
        damaged = flipped(stored, ZSTD_HEADER.size + (len(stored) - ZSTD_HEADER.size) // 2)
        try:
            zstd.decode(damaged, raw["bytes"])
        except (ValueError, zstandard.ZstdError):
            counts["zstd"] += 1
        else:
            raise RuntimeError(f"Zstd accepted a corrupt L2 record: {name}")

        stored = (seed / "aceapex" / name).read_bytes()
        damaged = flipped(stored, ACE_LENGTH.size + (len(stored) - ACE_LENGTH.size) // 2)
        decoded = MemoryBytes(raw["bytes"])
        try:
            ace.deserialize(MemoryBytes(damaged), decoded, None)
        except ValueError:
            counts["aceapex"] += 1
        else:
            if hashlib.sha256(read_bytes(decoded)).hexdigest() == raw["sha256"]:
                # A changed bit can lie in padding. The returned bytes are still correct.
                continue
            counts["aceapex"] += 1  # The live wrapper refuses the altered payload by SHA.
    return {"record_count": len(manifest["files"]), "rejected_by_codec_or_live_sha": counts,
            "aceapex_preserved_original_despite_bit_flip": len(manifest["files"]) - counts["aceapex"],
            "seed_manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
            "method": "flip mask 1 in the middle byte of raw data or of the codec payload on a separate copy",
            "scope": "codec and same SHA invariant as live host L1; original L2 files are unchanged"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seed", type=Path)
    parser.add_argument("ace_library", type=Path)
    args = parser.parse_args()
    print(json.dumps(check(args.seed, args.ace_library), indent=2))
