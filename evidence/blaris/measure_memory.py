#!/usr/bin/env python3
"""Account for requested live heap bytes on the frozen BLARIS-HAB trace."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def digest(path):
    with Path(path).open("rb") as stream:
        result = sha256()
        for data in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(data)
    return result.hexdigest()


def load(path):
    return json.loads(Path(path).read_text())


def main(prepared_path, accepted, out):
    prepared = load(prepared_path)
    original = prepared["input"]
    if digest(original) != prepared["corpus_sha256"]:
        raise ValueError("input changed")
    source = HERE / "region_memory.c"
    worker = out.with_suffix(".bin")
    subprocess.run(["gcc", "-O2", "-fno-builtin", "-std=gnu11", "-Wall", "-Wextra", "-Werror",
                    "-Wl,--export-dynamic", "-I", ROOT / "harness", source, "-ldl", "-o", worker],
                   check=True)
    report = {"request_bytes": 16384, "source_sha256": digest(source),
              "binary_sha256": digest(worker), "corpus_sha256": digest(original), "codecs": {}}
    for label, item in prepared["codecs"].items():
        state = item["state"]
        archive, library = state["archive"], state["library"]
        archive_sha = digest(archive)
        if archive_sha != state["artifacts"][archive]["sha256"] or state["sidecar"]:
            raise ValueError(f"{label}: archive changed or needs a sidecar")
        trace = accepted / f"{label}-region.jsonl"
        receipt = load(trace.with_suffix(".json"))
        if receipt["status"] != "CLEAN" or receipt["samples_sha256"] != digest(trace):
            raise ValueError(f"{label}: accepted trace differs")
        expected = [json.loads(line)["byte_offset"] for line in trace.read_text().splitlines()]
        measured = json.loads(subprocess.check_output([worker, library, archive, original], text=True))
        if len(expected) != 200 or [row["offset"] for row in measured["reads"]] != expected:
            raise ValueError(f"{label}: offsets differ")
        measured.update(archive_sha256=archive_sha, library_sha256=digest(library))
        measured["max_read_heap_bytes"] = max(row["peak"] for row in measured["reads"])
        measured["max_extra_heap_bytes"] = max(row["peak"] - row["before"] for row in measured["reads"])
        report["codecs"][label] = measured
    out.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prepared", type=Path)
    parser.add_argument("accepted", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    main(args.prepared, args.accepted, args.out)
