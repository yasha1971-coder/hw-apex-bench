"""Collect reproducibility and real-chromosome region receipts."""

import argparse
import gzip
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen

from extended_report import CODECS
from region import GRANULARITIES, cell, offsets
from run import AANoise, Pilot, aa, require, run
from search import chromosome


HG38 = ("https://hgdownload.soe.ucsc.edu/goldenPath/hg38/chromosomes/chr1.fa.gz", 253935557,
        "04ee6db2e94ccc4daddc168453189d8c17a01454ba67ac0443a73a0401408ee0")
HG38_ALT = "https://hgdownload.gi.ucsc.edu/goldenPath/hg38/chromosomes/chr1.fa.gz"
T2T_VIEWER = "https://www.ncbi.nlm.nih.gov/sviewer/viewer.fcgi?id=CP068277.2&db=nuccore&report=fasta&retmode=text"


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def fetch_fasta(path, url, size, checksum, prefix=False):
    part = path.with_suffix(".part")
    if prefix:
        try:
            with urlopen(url, timeout=120) as response, gzip.GzipFile(fileobj=response) as source:
                copy_fasta(source, part, size, next_record=b">")
        except (OSError, EOFError, ValueError):
            # The sequence viewer wraps differently. Restore the pinned record's 80-base lines.
            request = Request(T2T_VIEWER, headers={"Accept-Encoding": "gzip"})
            with urlopen(request, timeout=120) as reply, part.open("wb") as target:
                source = gzip.GzipFile(fileobj=reply) if reply.headers.get("Content-Encoding") == "gzip" else reply
                header = source.readline().rstrip(b"\r\n")
                require(header == b">CP068277.2 Homo sapiens isolate CHM13 chromosome 1", "unexpected T2T record header")
                target.write(header + b"\n")
                pending = b""
                for line in source:
                    line = line.rstrip(b"\r\n")
                    require(not line.startswith(b">"), "multiple records in T2T chromosome response")
                    pending += line
                    while len(pending) >= 80:
                        target.write(pending[:80] + b"\n")
                        pending = pending[80:]
                if pending:
                    target.write(pending + b"\n")
    else:
        fetch_hg38(part, url, size)
    require(part.stat().st_size == size and digest(part) == checksum, f"{path.name} does not match pinned FASTA")
    part.replace(path)


def fetch_hg38(target, url, size):
    with tempfile.TemporaryDirectory(dir=target.parent) as work:
        compressed = Path(work) / "chr1.fa.gz"
        for endpoint in (url, HG38_ALT):
            response = subprocess.run(["curl", "-fLsS", "--connect-timeout", "15", "--max-time", "120",
                                       "--retry", "2", "--retry-all-errors", "--retry-max-time", "45",
                                       "-o", compressed, endpoint])
            if response.returncode == 0:
                with gzip.open(compressed, "rb") as source:
                    copy_fasta(source, target, size, next_record=b"")
                return
        raise RuntimeError("hg38 chr1 download failed on both UCSC endpoints")


def copy_fasta(source, target, size, next_record):
    with target.open("wb") as output:
        remaining = size
        while remaining:
            chunk = source.read(min(remaining, 1 << 20))
            if not chunk:
                raise EOFError("pinned FASTA ended early")
            output.write(chunk)
            remaining -= len(chunk)
        if source.read(1) != next_record:
            raise ValueError("pinned FASTA boundary differs")


def reproducibility(pilot, directory):
    directory.mkdir()
    reference = chromosome(directory, "hg19", pilot.env)
    source = chromosome(directory, "hg38", pilot.env)
    source_digest = digest(source)
    records = {}

    def archive(codec, workers):
        with tempfile.TemporaryDirectory(dir=directory) as scratch:
            encoded, decoded = (Path(scratch) / name for name in ("archive", "restored"))

            def tool(name, *args, output=None, env=None):
                run(pilot.command(name, *args), output=output, env=pilot.env if env is None else env)

            if codec in ("ACEAPEX fast 3", "ACEAPEX interactive 2"):
                name, level = ("aceapex", 3) if codec == "ACEAPEX fast 3" else ("aceapex-interactive", 2)
                settings = pilot.env | {"ACEAPEX_BS": "65536", "LIT_CHUNK": "65536", "FSE_CHUNK": "4096"}
                tool(name, "c", "--in", source, "--out", encoded, "--level", level, "--threads", workers, env=settings)
                tool("access", "decode-ace", encoded, source.stat().st_size, 1, output=decoded)
            elif codec == "zstd 3":
                tool("zstd", "-q", "-3", f"-T{workers}", "-c", source, output=encoded)
                tool("zstd", "-q", "-dc", encoded, output=decoded)
            elif codec == "zstd-seekable 3":
                tool("access", "encode-zstd", source, 65536, output=encoded)
                tool("zstd", "-q", "-dc", encoded, output=decoded)
            elif codec == "xz 3":
                tool("xz", "-3", f"-T{workers}", "-c", source, output=encoded)
                tool("xz", "-dc", encoded, output=decoded)
            elif codec == "BGZF 3":
                tool("bgzip", "-@", workers, "-l", 3, "-c", source, output=encoded)
                tool("bgzip", "-dc", encoded, output=decoded)
            elif codec == "refrel3":
                tool("refrel3v1", "encode", reference, 16384, workers, source, encoded)
                tool("refrel3v1", "decode", reference, encoded, decoded)
            elif codec == "SDSL FM-index":
                tool("fm-index", "build", source, encoded)
                tool("fm-index", "restore", encoded, output=decoded)
            else:
                raise ValueError(codec)
            require(digest(decoded) == source_digest, f"{codec} round-trip differs at {workers} threads")
            return {"bytes": encoded.stat().st_size, "sha256": digest(encoded)}

    for codec, settings in CODECS.items():
        results = {str(threads): archive(codec, threads) for threads in settings}
        records[codec] = {"threads": results, "repeat1": archive(codec, 1) if settings else None}
    return {"input_sha256": source_digest, "reference_sha256": digest(reference), "rows": records}


def chromosome_regions(pilot, directory, runner):
    directory.mkdir()
    reference = json.loads((Path(__file__).resolve().parents[2] / "corpora.json").read_text())
    t2t = reference["t2t_chm13v2_0_chr1_record"]
    genomes = {"hg38 chr1": (*HG38, False),
               "T2T chr1": (reference[t2t["source"]]["url"], t2t["bytes"], t2t["sha256"], True)}
    results = {}
    for idx, (label, (url, size, sha256, prefix)) in enumerate(genomes.items()):
        path = directory / f"input-{idx}.fa"
        print(f"CAB phase: chr1-{idx}-download", flush=True)
        fetch_fasta(path, url, size, sha256, prefix=prefix)
        original = path.read_bytes()
        rows = []
        for g in GRANULARITIES:
            print(f"CAB phase: chr1-{idx}-block-{g}", flush=True)
            with tempfile.TemporaryDirectory(dir=directory, prefix=f"corpus-{idx}-g{g}-") as group:
                try:
                    rows.append(cell(pilot, Path(group), path, original, g, 4096, True, aa))
                except AANoise as error:
                    if runner != "macos-15":
                        raise
                    # cell completes all byte checks before entering the A/A gate.
                    print(f"{label}, block {g}: {error}. Timing withheld.", flush=True)
                    rows.append({"status": "aa_noise", "g": g, "aa": error.attempts,
                                 "offsets": offsets(size, 4096), "rows": []})
        results[label] = {"input_sha256": sha256, "input_bytes": size, "cells": rows}
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--runner", required=True)
    args = parser.parse_args()
    pilot = Pilot(args.work.resolve())
    output = args.output.resolve()
    print("CAB phase: axis9", flush=True)
    receipt = {"runner": args.runner, "axis9": reproducibility(pilot, pilot.work / "axis9")}
    output.write_text(json.dumps(receipt, allow_nan=False) + "\n", encoding="utf-8")
    receipt["axis10"] = chromosome_regions(pilot, pilot.work / "axis10", args.runner)
    output.write_text(json.dumps(receipt, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"CAB error: {type(error).__name__}", file=sys.stderr, flush=True)
        cause = getattr(error, "reason", error)
        if isinstance(cause, OSError) and isinstance(cause.errno, int):
            print(f"CAB errno: {cause.errno}", file=sys.stderr, flush=True)
        raise
