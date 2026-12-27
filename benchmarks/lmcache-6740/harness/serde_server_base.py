"""Launch upstream LMCache with the local filesystem L2 benchmark serde."""

import argparse
import hashlib
import os
from pathlib import Path
import sys

from lmcache.cli.main import main as run_lmcache
from lmcache.v1.distributed.serde import AsyncSerdeProcessor, register_serde_factory

from serde_codec import AceSerde, ZstdSerde, read_bytes


SERDE_NAME = "hw_bench_codec"


class AuditedSerde:
    """Check decoded KV before publication to L1 in correctness runs only."""

    def __init__(self, codec):
        self.codec = codec
        self.original = {}

    def estimate_serialized_size(self, layout):
        return self.codec.estimate_serialized_size(layout)

    def serialize(self, src, dst, key):
        count = self.codec.serialize(src, dst, key)
        self.original[key] = hashlib.sha256(read_bytes(src)).digest()
        return count

    def deserialize(self, src, dst, key):
        self.codec.deserialize(src, dst, key)
        if self.original.get(key) != hashlib.sha256(read_bytes(dst)).digest():
            raise ValueError("restored KV bytes differ from the pre-store bytes")
        print("HW_KV_SHA256_EQUAL", flush=True)


def register(mode, ace_library, audit=False, name=SERDE_NAME):
    def factory(_kwargs):
        codec = AceSerde(ace_library) if mode == "aceapex" else ZstdSerde()
        serializer = AuditedSerde(codec) if audit else codec
        return AsyncSerdeProcessor(serializer, serializer, max_workers=1,
                                   framed_variable_length=True)

    register_serde_factory(name, factory)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("aceapex", "zstd"))
    parser.add_argument("upstream_probe", type=Path,
                        help="directory containing the compiled ACEAPEX library")
    parser.add_argument("ace_library", type=Path)
    parser.add_argument("lmcache_args", nargs=argparse.REMAINDER)
    args = parser.parse_args(sys.argv[1:])
    library = args.upstream_probe / args.ace_library
    register(args.mode, library, audit=os.environ.get("HW_SERDE_AUDIT") == "1")
    run_lmcache(args.lmcache_args)


if __name__ == "__main__":
    main()
