"""Reproduce the kvbytepack ccbd719 byte-split control on its published NPZ."""

import argparse
import hashlib
from pathlib import Path


PAYLOAD_SHA256 = "8596ac9a5b7475ee61b26c72847966ec846cb02ccee934868725db298143c211"
EXPECTED_BYTES = 5_471_264
FRAME_BYTES = 16_384


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("payload", type=Path, help="Published kv_payloads.npz at revision d4039cd")
    args = parser.parse_args()

    with args.payload.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != PAYLOAD_SHA256:
            raise SystemExit("Unexpected kvbytepack payload SHA-256")

    import numpy as np
    import zstandard

    compressor = zstandard.ZstdCompressor(level=1)
    decompressor = zstandard.ZstdDecompressor()
    records = (("ctx128", slice(None)), ("ctx512", slice(0, 256)), ("ctx512", slice(256, 512)))
    raw_bytes, packed_bytes, frames = 0, 0, 0
    with np.load(args.payload, allow_pickle=False) as archive:
        for prefix, token_range in records:
            parts = [np.ascontiguousarray(archive[f"{prefix}_{kind}_{layer:02d}"][token_range])
                     .view(np.uint8).ravel() for layer in range(24) for kind in "KV"]
            record = np.concatenate(parts)
            raw_bytes += len(record)
            for plane in (record[1::2].tobytes(), record[0::2].tobytes()):
                for offset in range(0, len(plane), FRAME_BYTES):
                    frame = plane[offset:offset + FRAME_BYTES]
                    packed = compressor.compress(frame)
                    if decompressor.decompress(packed) != frame:
                        raise SystemExit("kvbytepack method-control round trip failed")
                    packed_bytes += len(packed)
                    frames += 1

    print(f"raw_bytes {raw_bytes} frames {frames} payload_bytes {packed_bytes} "
          f"ratio {raw_bytes / packed_bytes:.4f}x")
    if packed_bytes != EXPECTED_BYTES:
        raise SystemExit(f"Expected {EXPECTED_BYTES} packed bytes")


if __name__ == "__main__":
    main()
