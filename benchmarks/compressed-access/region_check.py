"""Reproduce the REGION-CHECK grid. Prepare outside the benchmark lock."""

import argparse
import json
from statistics import median
from pathlib import Path

from region import GRANULARITIES, cell, prepare, work_counts
from run import Pilot, aa, fixture, require, sha

HASHES = {
    "chr1": "04ee6db2e94ccc4daddc168453189d8c17a01454ba67ac0443a73a0401408ee0",
    "fixture": "4e56a51f59dcef6111f6c649d3f00456337de532825096402f1d1548b305deb4",
}


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("check", "time", "count"))
    parser.add_argument("work", type=Path)
    parser.add_argument("chr1", type=Path)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    base = args.work.resolve()
    pilot = Pilot(base)
    sample = base / "fixture.bin"
    if not sample.is_file():
        require(args.phase == "check", "prepare fixture before timing")
        fixture(sample, 24)
    corpus = {"chr1": args.chr1.resolve(), "fixture": sample}
    if args.phase == "count":
        receipt = base / "results.json"
        previous = json.loads(receipt.read_text())
        filenames = {"aceapex": "ace", "zstd": "zst", "bgzf": "bgzf", "rapidgzip": "bgzf"}
        for entry in previous:
            g, request = entry["g"], entry["request"]
            directory = base / f"{entry['corpus']}-{g}"
            trace = directory / f"reads-{g}-{request}.txt"
            for row in entry["rows"]:
                codec = row["codec"]
                index = directory / "bgzf.gzi" if codec in {"bgzf", "rapidgzip"} else None
                work = work_counts(pilot, codec, corpus[entry["corpus"]], directory / filenames[codec], index,
                                   g, request, trace)
                require(len(work) == len(entry["offsets"]), "invalid counter receipt")
                row.update(work=work, archive_bytes=median(r[0] for r in work), decoded_bytes=median(r[1] for r in work))
        (base / "results-audited.json").write_text(json.dumps(previous) + "\n", encoding="ascii")
        return
    records = []
    for name, raw in corpus.items():
        if args.smoke and name != "fixture":
            continue
        original = raw.read_bytes()
        require(sha(original) == HASHES[name], f"{name} SHA-256 differs")
        groups = (16384,) if args.smoke else GRANULARITIES
        for g in groups:
            directory = base / f"{name}-{g}"
            if args.phase == "check":
                archives = prepare(pilot, directory, raw, g)
            else:
                ace, zstd, bgzf, index = (directory / path for path in ("ace", "zst", "bgzf", "bgzf.gzi"))
                archives = {"aceapex": (ace, None), "zstd": (zstd, None),
                            "bgzf": (bgzf, index), "rapidgzip": (bgzf, index)}
            lengths = (4096, 16384) if name == "chr1" and g == 16384 else (4096,)
            for request in lengths:
                measured = cell(pilot, directory, raw, original, g, request, args.phase == "time", aa,
                                archives=archives, verify=args.phase == "check")
                if measured is not None:
                    records.append(dict(corpus=name, g=g, request=request, **measured))
                    (base / "results.json").write_text(json.dumps(records) + "\n", encoding="ascii")
                print(f"{args.phase} {name} g={g} read={request}", flush=True)


if __name__ == "__main__":
    run()
