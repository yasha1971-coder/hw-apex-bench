#!/usr/bin/env python3
"""Separate CLI comparison on the same 26 pieces, with tmpfs I/O."""

import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

SIZE = 8 * 1024 * 1024
SOURCE_SHA256 = "a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2"


def run(command):
    subprocess.run(command, check=True, stdout=subprocess.DEVNULL)


def prepare(source, scratch):
    digest = hashlib.sha256()
    pieces = []
    with source.open("rb") as stream:
        while chunk := stream.read(SIZE):
            digest.update(chunk)
            piece = scratch / f"p{len(pieces):02}"
            piece.write_bytes(chunk)
            pieces.append(piece)
    if len(pieces) != 26 or pieces[-1].stat().st_size != 2_232_320 or digest.hexdigest() != SOURCE_SHA256:
        raise ValueError("Silesia or judge pieces do not match the pinned input")
    return pieces


def measure(work, source):
    kanzi = work / "tb/build/kanzi-cpp/kanzi_static"
    model = work / "r66-cli"

    def command(codec, mode, input_path, output_path):
        if codec == "r66":
            return [model, mode, input_path, output_path]
        opts = [f"-l{codec[-1]}"] if mode == "c" else []
        return [kanzi, f"-{mode}", f"--input={input_path}", f"--output={output_path}", "-j1", "-f", "-v0", *opts]

    with tempfile.TemporaryDirectory(prefix="hw-kanzi8-r66-", dir="/dev/shm") as tmp:
        scratch = Path(tmp)
        pieces = prepare(source, scratch)
        codecs = ("kanzi8", "kanzi9", "r66")
        archives = {codec: [scratch / f"{piece.name}.{codec}" for piece in pieces] for codec in codecs}
        outputs = [scratch / f"{piece.name}.decoded" for piece in pieces]
        for codec in codecs:
            for piece, archive in zip(pieces, archives[codec]):
                run(command(codec, "c", piece, archive))
            print(f"prepared {codec}", file=sys.stderr, flush=True)

        def decode_pass(codec):
            commands = [command(codec, "d", archive, output) for archive, output in zip(archives[codec], outputs)]
            warm_start = time.monotonic()
            while time.monotonic() - warm_start < 0.25:
                run(commands[0])
            start = time.monotonic()
            for args in commands:
                run(args)
            elapsed = time.monotonic() - start
            for piece, output in zip(pieces, outputs):
                if output.read_bytes() != piece.read_bytes():
                    raise ValueError(f"{codec}: byte mismatch in {piece.name}")
            return elapsed

        gate = []
        for _ in range(3):
            first, second = (decode_pass("kanzi8") for _ in range(2))
            gap = abs(first / second - 1)
            gate.append({"seconds": [first, second], "gap_percent": 100 * gap})
            print(f"CLI A/A {gap:.4%}", file=sys.stderr, flush=True)
            if gap <= 0.01:
                break
        else:
            print(json.dumps({"aa": gate, "status": "A/A FAIL"}, indent=2))
            return 5

        samples = {codec: [] for codec in codecs}
        for order in (codecs, codecs[::-1], codecs):
            for codec in order:
                samples[codec].append(decode_pass(codec))
                print(f"decoded {codec} {samples[codec][-1]:.6f} s", file=sys.stderr, flush=True)
        data = {}
        original = sum(piece.stat().st_size for piece in pieces)
        for codec in codecs:
            per_archive = [{"part": part.name, "bytes": arc.stat().st_size,
                            "sha256": hashlib.sha256(arc.read_bytes()).hexdigest()}
                           for part, arc in zip(pieces, archives[codec])]
            stored = sum(arc["bytes"] for arc in per_archive)
            d_rate = original / statistics.median(samples[codec]) / 1e6
            data[codec] = {"bytes": stored, "ratio": 100 * stored / original, "mbps": d_rate,
                           "seconds": samples[codec], "archives": per_archive}
        print(json.dumps({"aa": gate, "status": "PASS", "rows": data}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(measure(Path(sys.argv[1]), Path(sys.argv[2])))
