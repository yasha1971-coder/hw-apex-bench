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


def measure(work, source, prior_receipt=None):
    kanzi = work / "tb/build/kanzi-cpp/kanzi_static"
    model = work / "r66-cli"
    reuse = {}
    if prior_receipt is not None:
        prior_bytes = prior_receipt.read_bytes()
        prior = json.loads(prior_bytes)
        row = prior["rows"]["r66"]
        if (prior["status"] != "PASS" or len(row["archives"]) != 26
                or len(row["seconds"]) != 3 or min(row["seconds"]) <= 0):
            raise ValueError("invalid prior r66 receipt")
        reuse = {"r66": row, "sha256": hashlib.sha256(prior_bytes).hexdigest()}

    def command(codec, mode, input_path, output_path):
        if codec == "r66":
            return [model, mode, input_path, output_path]
        opts = [f"--level={codec[-1]}"] if mode == "c" else []
        return [kanzi, f"-{mode}", f"--input={input_path}", f"--output={output_path}",
                "--jobs=1", "-f", "--verbose=0", *opts]

    def inspect(codec, archive):
        if codec == "r66":
            return
        info = subprocess.run([kanzi, "-y", f"--input={archive}", "--verbose=4"],
                              check=True, text=True, capture_output=True).stdout
        expected = {"kanzi8": "TPAQ", "kanzi9": "TPAQX"}[codec]
        for line in info.splitlines():
            columns = [text.strip() for text in line.split("|")]
            if len(columns) >= 10 and columns[1] == archive.name and columns[8] == expected:
                return
        raise ValueError(f"{archive.name}: expected entropy {expected}; {info}")

    with tempfile.TemporaryDirectory(prefix="hw-kanzi8-r66-", dir="/dev/shm") as tmp:
        scratch = Path(tmp)
        pieces = prepare(source, scratch)
        codecs = ("kanzi8", "kanzi9") if reuse else ("kanzi8", "kanzi9", "r66")
        archives = {codec: [scratch / f"{piece.name}.{codec}" for piece in pieces] for codec in codecs}
        outputs = [scratch / f"{piece.name}.decoded" for piece in pieces]
        for codec in codecs:
            for piece, archive in zip(pieces, archives[codec]):
                run(command(codec, "c", piece, archive))
                inspect(codec, archive)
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
        if reuse:
            data["r66"] = reuse["r66"]
        print(json.dumps({"aa": gate, "status": "PASS", "rows": data,
                          "r66_source_sha256": reuse.get("sha256")}, indent=2))
    return 0


if __name__ == "__main__":
    prior_receipt = Path(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3] else None
    sys.exit(measure(Path(sys.argv[1]), Path(sys.argv[2]), prior_receipt))
