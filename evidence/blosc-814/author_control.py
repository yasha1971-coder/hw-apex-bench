"""Untimed known answer with the author's exact Python package releases."""

from hashlib import sha256
import json
import struct

import blosc
import blosc2
import numpy as np


def main():
    versions = [blosc.__version__, blosc.VERSION_STRING, blosc2.__version__, blosc2.blosclib_version, np.__version__]
    if versions != ["1.11.4", "1.21.7.dev", "4.14.1", "3.3.5 ($Date:: 2026-09-24 #$)", "1.26.4"]:
        raise ValueError(f"unexpected author package versions: {versions}")
    raw = np.cumsum(np.random.default_rng(0).integers(0, 3, 2**19)).astype("<u2").tobytes()
    blosc.set_nthreads(1)
    blosc2.set_nthreads(1)
    output = {"versions": versions, "input_sha256": sha256(raw).hexdigest(), "cases": {}}
    for codec in ("lz4", "blosclz"):
        code = getattr(blosc2.Codec, codec.upper())
        def modern():
            return blosc2.compress(raw, typesize=2, clevel=5, filter=blosc2.Filter.SHUFFLE, codec=code)
        first = blosc.compress(raw, typesize=2, clevel=5, shuffle=blosc.SHUFFLE, cname=codec)
        default = modern()
        block = struct.unpack_from("<I", first, 8)[0]
        blosc2.set_blocksize(block)
        try:
            fixed = modern()
        finally:
            blosc2.set_blocksize(0)
        assert blosc.decompress(first) == raw and blosc2.decompress(default) == raw and blosc2.decompress(fixed) == raw
        output["cases"][codec] = [{"actual_block": struct.unpack_from("<I", chunk, 8)[0], "bytes": len(chunk),
                                  "ratio": f"{len(raw) / len(chunk):.2f}", "sha256": sha256(chunk).hexdigest()}
                                 for chunk in (first, default, fixed)]
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
