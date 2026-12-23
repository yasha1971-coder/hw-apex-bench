#!/usr/bin/env python3
"""Download pinned corpora and refresh CPU-only measurements on a free runner."""

import argparse
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import sys

from cpu import CODECS, ORDER, capacity, gap, sha
from ra_results import RA_LABEL, ra_receipt
from fetch_fastq_prefix import fetch_prefix


CHR1 = ("chr1.fa", 253935557, "04ee6db2e94ccc4daddc168453189d8c17a01454ba67ac0443a73a0401408ee0")
FASTQ = ("clean.fastq", 1339040170, "4904f5398e602a1e7fb0f9490897f7dc2bbf36d4faf045e33dd8d0770284cf60")
CHR_URLS = (
    "https://hgdownload.soe.ucsc.edu/goldenPath/hg38/chromosomes/chr1.fa.gz",
    "https://hgdownload.gi.ucsc.edu/goldenPath/hg38/chromosomes/chr1.fa.gz",
)
DOWNLOAD = ("curl", "-fLSs", "--connect-timeout", "15", "--max-time", "600", "--proto", "=https", "--proto-redir", "=https")


def require(condition, why):
    if not condition:
        raise ValueError(why)


def fetch(corpus, work, receipt_dir):
    name, size, digest = corpus
    target = work / name
    partial = target.with_suffix(target.suffix + ".part")
    if corpus == CHR1:
        compressed = work / "chr1.fa.gz"
        for url in CHR_URLS:
            if subprocess.run((*DOWNLOAD, "--retry", "2", "-o", compressed, url)).returncode == 0:
                break
        else:
            raise RuntimeError("Both pinned chr1 endpoints failed")
        with partial.open("wb") as output:
            subprocess.run(("gzip", "-dc", compressed), stdout=output, check=True)
        compressed.unlink()
    else:
        # Download a bounded contiguous gzip prefix. A range retry is written to
        # its own file, so a failed network attempt cannot duplicate the stream.
        prefix_dir = work / "fastq-prefix"
        try:
            prefix = fetch_prefix(prefix_dir)
        finally:
            for receipt in prefix_dir.glob("*.json"):
                (receipt_dir / f"fastq-{receipt.name}").write_bytes(receipt.read_bytes())
        with partial.open("wb") as output:
            with subprocess.Popen(("gzip", "-dc", prefix), stdout=subprocess.PIPE) as decoder:
                subprocess.run(("head", "-n", "20000000"), stdin=decoder.stdout, stdout=output, check=True)
                decoder.stdout.close()
            require(decoder.returncode in (0, -13, 141), "FASTQ gzip failed")
    require(partial.stat().st_size == size and sha(partial) == digest, f"{name} size/SHA mismatch")
    partial.replace(target)
    if corpus == FASTQ:
        prefix.unlink()
        for chunk in prefix.parent.glob("chunk-*.gzpart"):
            chunk.unlink()
    return target


def accepted_table(receipt, corpus, threads):
    name, size, digest = corpus
    records = [json.loads(line) for line in receipt.read_text(encoding="utf-8").splitlines()]
    require(len(records) >= 2, "incomplete CPU receipt")
    passport = records[0]
    require(passport["type"] == "passport" and passport["stage"] == "time" and
            passport["input_sha256"] == digest and passport["input_bytes"] == size, "incorrect CPU passport")
    require(passport["cpu_capacity"] >= max(threads) and passport["requested_threads"] == list(threads) and
            passport["unsupported_full_t16"] == (passport["cpu_capacity"] < 16), "incorrect worker capacity")
    require(records[-1]["type"] == "complete", "incomplete CPU receipt")
    metadata = passport["archive_metadata"]
    expected = {(codec, "full", count) for codec in CODECS for count in threads}
    expected.update((codec, "section", read) for codec in CODECS for read in (4096, 65536))
    cells = {}
    section_proofs = {}
    for row in records[1:-1]:
        kind = row["type"]
        codec = row["codec"]
        require(kind in ("full", "section") and codec in CODECS, "unexpected CPU measurement")
        archive = metadata[codec]
        key = (codec, kind, row["threads"] if kind == "full" else row["length"])
        require(key in expected and key not in cells and row["archive_sha256"] == archive["archive_sha256"],
                "extra, duplicate or wrong-archive CPU cell")
        require(row["order"] == ORDER, "A/A order differs")
        load_pass = not (row["begin"]["concurrent_cpu_gt10"] or row["end"]["concurrent_cpu_gt10"])
        require(type(row["load_pass"]) is bool and row["load_pass"] == load_pass,
                "inconsistent concurrent-load decision")
        if kind == "full":
            require(row["output_sha256"] == digest, "full output SHA differs")
            samples = row["samples"]
            require(len(samples) == len(ORDER) and all(t >= 1000000000 and count > 0 for t, count in samples),
                    "incomplete full samples")
            times = [elapsed / count for elapsed, count in samples]
            passes = gap(times) <= (2 if key[2] == 1 else 5)
            require(passes == row["aa_pass"], "inconsistent full A/A decision")
            cells[key] = (statistics.median(times) / 1e6 if passes else None) if load_pass else "LOADED"
        else:
            samples = row["samples_ns"]
            require(row["requests"] == 1000 and len(samples) == len(ORDER) and
                    all(len(batch) == 1000 and min(batch) > 0 for batch in samples), "incomplete section samples")
            proof = (row["trace_sha256"], row["output_sha256"])
            require(section_proofs.setdefault(key[2], proof) == proof, "section identity differs between codecs")
            p50 = [statistics.median(batch) for batch in samples]
            p99 = [sorted(batch)[math.ceil(.99 * len(batch)) - 1] for batch in samples]
            passes = [gap(values) <= 2 for values in (p50, p99)]
            require(passes == [row["aa_p50_pass"], row["aa_p99_pass"]], "inconsistent section A/A decision")
            cells[key] = [(statistics.median(values) / 1e3 if passed else None) if load_pass else "LOADED"
                          for values, passed in zip((p50, p99), passes)]
    require(cells.keys() == expected, "missing CPU cells")

    def show(value):
        if value is None:
            return "Withheld (A/A)"
        return value if isinstance(value, str) else f"{value:.3f}"

    rows = []
    for codec in CODECS:
        stored = metadata[codec]["archive_bytes"] + metadata[codec]["index_bytes"]
        row = [name, codec, f"{stored:,}", f"{100 * stored / size:.3f}%", show(cells[codec, "full", 1]),
               show(cells[codec, "full", 16]) if 16 in threads else "Unavailable (runner capacity)"]
        for read in (4096, 65536):
            row.extend(show(value) for value in cells[codec, "section", read])
        rows.append("| " + " | ".join(row) + " |")
    return rows


def accepted_ra_table(receipt, corpus, threads, baseline_dir):
    name, size, _ = corpus
    passport, cells = ra_receipt(receipt, name, baseline_dir, threads=threads, require_ace_core=False)
    stored = passport["archive_metadata"]["aceapex"]["archive_bytes"]

    def show(value):
        if value is None:
            return "Withheld (A/A)"
        return value if isinstance(value, str) else f"{value:.3f}"

    row = [name, RA_LABEL, f"{stored:,}", f"{100 * stored / size:.3f}%", show(cells["full", "aceapex", 1]),
           show(cells["full", "aceapex", 16]) if 16 in threads else "Unavailable (runner capacity)"]
    for read in (4096, 65536):
        row.extend(show(value) for value in cells["section", "aceapex", read]["time"])
    return "| " + " | ".join(row) + " |"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--ra-build", type=Path, help="separate build of the accepted pinned --ra profile")
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    args.output.mkdir(parents=True, exist_ok=True)
    _, cpu_capacity = capacity()
    require(cpu_capacity >= 1, "runner has no admitted CPU")
    threads = (1, 16) if cpu_capacity >= 16 else (1,)
    rows = []
    blockers = []
    for corpus in (CHR1, FASTQ):
        name, _, digest = corpus
        try:
            raw = fetch(corpus, args.work, args.output)
        except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as error:
            blockers.append(f"- {name}: {type(error).__name__}. Inspect the job log and raw receipt.")
            print(f"{name}: {error}", file=sys.stderr)
            continue

        profiles = [(False, args.build)]
        if args.ra_build:
            profiles.append((True, args.ra_build))
        for ra, build in profiles:
            label = name + ("-ra" if ra else "")
            try:
                archive_work = args.work / label.replace(".", "-")
                command = [sys.executable, Path(__file__).with_name("cpu.py"), "--input", raw,
                           "--sha256", digest, "--build", build, "--work", archive_work,
                           "--threads", ",".join(str(count) for count in threads)]
                if ra:
                    command.append("--ace-ra")
                for stage in ("prepare-only", "check-only", "measure"):
                    path = args.output / f"{label}-{stage}.jsonl"
                    child = [*command, "--output", path, f"--{stage}"]
                    if stage == "measure":
                        child = ["flock", str(args.work / "ovh-bench.lock"), "env", "HW_TRUNK_LOCKED=1", *child]
                    subprocess.run(child, check=True)
                if ra:
                    baseline_dir = Path(__file__).resolve().parents[2] / "evidence/hw-trunk-gpu-1"
                    rows.append(accepted_ra_table(path, corpus, threads, baseline_dir))
                else:
                    rows.extend(accepted_table(path, corpus, threads))
            except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as error:
                blockers.append(f"- {label}: {type(error).__name__}. Inspect the job log and raw receipt.")
                print(f"{label}: {error}", file=sys.stderr)

    lines = ["# Monthly genomic CPU refresh", "", f"Free runner CPU capacity: {cpu_capacity} logical CPUs. These rows have a new CPU passport.",
             "The accepted CPU/H100 and --ra tables remain the previously reviewed snapshots.", "",
             "| Corpus | Codec | Stored B | Input % | Full t1 ms | Full t16 ms | 4 KiB p50 µs | 4 KiB p99 µs | 64 KiB p50 µs | 64 KiB p99 µs |",
             "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |", *rows, ""]
    if blockers:
        lines += ["## Incomplete corpora", "", *blockers, ""]
    (args.output / "SUMMARY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return int(bool(blockers))


if __name__ == "__main__":
    sys.exit(main())
