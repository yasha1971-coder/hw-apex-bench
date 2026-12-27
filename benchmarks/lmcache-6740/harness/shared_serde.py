"""Attach SHA-256 checks to actual host L1 destinations on a seeded replay."""

import argparse
import hashlib
import json
import os
from pathlib import Path

from lmcache.v1.distributed.key_codec import encode_fs_filename
from lmcache.v1.distributed.l2_adapters import fs_l2_adapter
from serde_server_base import (
    AceSerde, AsyncSerdeProcessor, SERDE_NAME, ZstdSerde, read_bytes, register_serde_factory, run_lmcache,
)


def check_record(name, data, records):
    expected = records[name]
    if len(data) != expected["bytes"] or hashlib.sha256(data).hexdigest() != expected["sha256"]:
        raise ValueError(f"Live host L1 KV differs from the shared raw record: {name}")
    print("HW_GATE_L1_SHA256_EQUAL " + name, flush=True)


def install_raw_check(records):
    # The pinned buffered FS path reads into the host L1 destination before publishing
    # the load completion. This experiment uses full reads, with no O_DIRECT or read-ahead.
    original = fs_l2_adapter._async_readinto_full

    async def read_checked(file, target):
        count = await original(file, target)
        name = Path(file.name).name
        if count == len(target):
            check_record(name, target, records)
        return count

    fs_l2_adapter._async_readinto_full = read_checked


class SharedSeedSerde:
    def __init__(self, codec, records):
        self.codec = codec
        self.records = records

    def estimate_serialized_size(self, layout):
        return self.codec.estimate_serialized_size(layout)

    def serialize(self, src, dst, key):
        return self.codec.serialize(src, dst, key)

    def deserialize(self, src, dst, key):
        self.codec.deserialize(src, dst, key)
        check_record(encode_fs_filename(key), read_bytes(dst), self.records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("raw", "zstd", "aceapex"))
    parser.add_argument("upstream_probe", type=Path)
    parser.add_argument("ace_library", type=Path)
    parser.add_argument("lmcache_args", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    manifest = json.loads(Path(os.environ["HW_SEED_MANIFEST"]).read_bytes())
    records = {row["name"]: row["raw"] for row in manifest["files"]}

    if args.mode == "raw":
        install_raw_check(records)
    else:
        def factory(_config):
            library = args.upstream_probe / args.ace_library
            codec = AceSerde(library) if args.mode == "aceapex" else ZstdSerde()
            checked = SharedSeedSerde(codec, records)
            return AsyncSerdeProcessor(checked, checked, max_workers=1, framed_variable_length=True)

        register_serde_factory(SERDE_NAME, factory)
    run_lmcache(args.lmcache_args)


if __name__ == "__main__":
    main()
