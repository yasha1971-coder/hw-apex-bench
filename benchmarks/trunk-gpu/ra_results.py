#!/usr/bin/env python3
"""Render the CPU-only, pinned ACEAPEX --ra rows from validated receipts."""

import argparse
import json
from pathlib import Path
import re

from render_results import INPUTS, INPUT_BYTES, WIDTHS, audit_cpu_row, cpu_receipt, metric, pair, require


RA_PIN = "e39a69600edc22ea075ae68fc1d7adfcd15c40c9"
RA_MERGE = "9bb3900f7bed45fcc9780db5c75c3cce2ad0c952"
RA_TREE = "f6b421ae54c8f585c77f4962f7e9c10b32b0b596"
RA_PROFILE = "default level 12 --ra, 64 KiB blocks, 1 writer thread"
RA_LABEL = "ACEAPEX v2 / 12 --ra (64 KiB)"


def valid_sha(value):
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def validate_ra_passport(passport, corpus, threads, require_ace_core=True):
    require(passport["type"] == "passport" and passport["stage"] == "time" and
            passport["input_sha256"] == INPUTS[corpus] and passport["input_bytes"] == INPUT_BYTES[corpus],
            "RA input or stage differs")
    require(threads in ((1,), (1, 16)) and passport["requested_threads"] == list(threads) and
            passport["cpu_capacity"] >= max(threads) and passport["unsupported_full_t16"] == (passport["cpu_capacity"] < 16),
            "RA thread count or runner capacity differs")
    require(f"ACEAPEX 2.9.3 {RA_PIN}" in passport["build"] and passport["config"]["aceapex"] == RA_PROFILE,
            "RA source or encoder flags differ")
    for binary in ("aceapex", "cpu_bench"):
        require(any(re.fullmatch(r"[0-9a-f]{64}  (?:.*/)?" + binary, line) for line in passport["build"]),
                f"RA passport does not identify binary {binary}")
    require(all(valid_sha(passport["harness_source_sha256"][name]) for name in ("cpu.py", "cpu_bench.cpp", "build_cpu.sh")),
            "RA harness source identity missing")
    model = next((line for line in passport["host"] if line.startswith("Model name:")), "")
    require(bool(model) and (not require_ace_core or "AMD EPYC 4344P" in model), "RA host model differs")
    archives = passport["archive_metadata"]
    require(set(archives) == {"aceapex"}, "RA receipt codec set differs")
    archive = archives["aceapex"]
    require(archive["format_version"] == 2 and archive["block_bytes"] == 65536 and
            archive["blocks"] == (INPUT_BYTES[corpus] + 65535) // 65536 and archive["archive_bytes"] > 0 and
            valid_sha(archive["archive_sha256"]) and archive["index_bytes"] == 0 and archive["index_sha256"] is None,
            "RA archive is not the selected v2/64 KiB geometry")
    return archives


def load_ra_receipt(path, corpus, threads, require_ace_core):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    require(len(rows) >= 2 and rows[-1]["type"] == "complete", "incomplete RA receipt")
    validate_ra_passport(rows[0], corpus, threads, require_ace_core)
    return rows[0], rows[1:-1]


def baseline_sections(directory, corpus):
    stem = "chr1" if corpus == "chr1.fa" else "fastq"
    _, _, sections = cpu_receipt(directory / f"cpu-{stem}.jsonl", corpus,
                                 tuple(sorted(directory.glob(f"cpu-{stem}-retry*.jsonl"))))
    return {width: (sections["aceapex", width]["sha"], sections["aceapex", width]["trace"]) for width in WIDTHS}


def ra_receipt(path, corpus, baseline_dir, retries=(), threads=(1, 16), require_ace_core=True):
    passport, original = load_ra_receipt(path, corpus, threads, require_ace_core)
    archives = passport["archive_metadata"]
    baseline = baseline_sections(baseline_dir, corpus)

    def audit(row):
        key, value, passed = audit_cpu_row(row, corpus, archives)
        if key[0] == "section":
            require((value["sha"], value["trace"]) == baseline[key[2]], "RA range differs from frozen default-profile reference")
        return key, value, passed

    expected = {("full", "aceapex", count) for count in threads}
    expected.update(("section", "aceapex", width) for width in WIDTHS)
    selected, original_rows, retry_counts = {}, {}, {}
    for row in original:
        key, value, passed = audit(row)
        require(key in expected and key not in selected, "unexpected or repeated RA cell")
        original_rows[key] = row
        selected[key] = (value, passed)
    require(set(selected) == expected, "missing RA cells")
    require(set(passport["selected_cells"]) == {":".join(str(x) for x in key) for key in expected},
            "RA initial selected-cell inventory differs")

    for retry in retries:
        p, rows = load_ra_receipt(retry, corpus, threads, require_ace_core)
        require(p["archive_metadata"] == archives and p["build"] == passport["build"] and
                p["config"] == passport["config"] and p["input_bytes"] == passport["input_bytes"], "RA retry changed passport")
        require(all(p["harness_source_sha256"][name] == passport["harness_source_sha256"][name]
                    for name in ("cpu_bench.cpp", "build_cpu.sh")), "RA retry changed timed native source or build")
        seen = set()
        for row in rows:
            key, value, passed = audit(row)
            require(key in expected and key not in seen and not selected[key][1] and not original_rows[key]["load_pass"],
                    "RA retry repeated a clean or unregistered original cell")
            seen.add(key)
            origin = original_rows[key]
            require(all(origin.get(field) == row.get(field) for field in ("pinned_cpus", "output_sha256", "trace_sha256", "archive_sha256")),
                    "RA retry changed pins, bytes or offsets")
            retry_counts[key] = retry_counts.get(key, 0) + 1
            require(retry_counts[key] <= 2, "RA retry budget exceeded")
            if passed:
                selected[key] = (value, True)
        require(set(p["selected_cells"]) == {":".join(str(x) for x in key) for key in seen}, "RA retry selected-cell inventory differs")

    return passport, {key: value for key, (value, _) in selected.items()}


def load_size_control(path):
    receipt = json.loads(path.read_text(encoding="utf-8"))
    require(valid_sha(receipt["source_receipt_sha256"]) and f"ACEAPEX 2.9.3 {RA_PIN}" in receipt["build"],
            "same-head size-control source identity differs")
    require(any(re.fullmatch(r"[0-9a-f]{64}  (?:.*/)?aceapex", line) for line in receipt["build"]),
            "same-head size-control encoder binary identity missing")
    names = {"chr1": "chr1.fa", "fastq": "clean.fastq"}
    values = {}
    for row in receipt["rows"]:
        corpus = names[row["corpus"]]
        require(corpus not in values and row["input_sha256"] == row["output_sha256"] == INPUTS[corpus] and
                row["profile"] == "default level 12 (without --ra), size only", "same-head size-control input, output or profile differs")
        archive = row["archive_metadata"]
        require(archive["format_version"] == 2 and archive["block_bytes"] == 1048576 and
                archive["blocks"] == (INPUT_BYTES[corpus] + 1048575) // 1048576 and
                isinstance(archive["archive_bytes"], int) and archive["archive_bytes"] > 0 and
                valid_sha(archive["archive_sha256"]) and archive["index_bytes"] == 0 and archive["index_sha256"] is None,
                "same-head size-control archive geometry differs")
        values[corpus] = archive
    require(set(values) == set(INPUTS), "same-head size-control corpus set differs")
    return values, receipt["build"]


def render(cpu_paths, baseline_dir, retries=((), ()), size_control=None):
    require(len(cpu_paths) == len(retries) == len(INPUTS), "RA corpus set differs")
    lines = ["# Region-access profile · ACEAPEX v2 --ra", "",
             f"CPU-only measurements of level 12 `--ra` with 64 KiB independent blocks at pre-merge source `{RA_PIN}` (version header 2.9.3). "
             f"Upstream [PR #133](https://github.com/yasha1971-coder/aceapex/pull/133) merged into dev on 2026-12-18T10:07:48Z as `{RA_MERGE}`. "
             f"The merge and the measured parent have identical Git tree `{RA_TREE}`. These timings and binary hashes belong to the recorded pre-merge build. "
             "The default-profile CPU/H100 table retains its original archives and measurements. The RA archive is a separate v2 archive. "
             "The new source also changes Zstd frame checksums and CPU XXH3; differences between these snapshots include the source change. "
             "GPU cells are marked N/S because this profile has no GPU measurement. Full decode is in ms and region p50 / p99 in µs.", "",
             "| Corpus | Codec | Stored B | Stored % | CPU full t1 ms | CPU full t16 ms | H100 full VRAM ms | H100 H2D + decode ms | CPU 4 KiB µs | CPU 64 KiB µs | H100 4 KiB µs | H100 64 KiB µs |",
             "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- |"]
    identities = []
    forecasts = {}
    encoder_binaries = set()
    for corpus, path, retry_paths in zip(INPUTS, cpu_paths, retries):
        passport, values = ra_receipt(path, corpus, baseline_dir, retry_paths)
        archive = passport["archive_metadata"]["aceapex"]
        raw, stored = passport["input_bytes"], archive["archive_bytes"]
        encoder_binaries.update(line.split()[0] for line in passport["build"]
                                if re.fullmatch(r"[0-9a-f]{64}  (?:.*/)?aceapex", line))
        cells = [corpus, RA_LABEL, f"{stored:,}", f"{100 * stored / raw:.3f}",
                 *[metric(values["full", "aceapex", count]) for count in (1, 16)], "N/S", "N/S",
                 *[pair(values["section", "aceapex", width]["time"]) for width in WIDTHS], "N/S", "N/S"]
        lines.append("| " + " | ".join(cells) + " |")
        identities.append((corpus, archive["archive_sha256"], stored))
        stem = "chr1" if corpus == "chr1.fa" else "fastq"
        with (baseline_dir / f"cpu-{stem}.jsonl").open(encoding="utf-8") as source:
            old = json.loads(source.readline())["archive_metadata"]["aceapex"]
        previous = old["archive_bytes"] + old["index_bytes"]
        forecasts[corpus] = (values["section", "aceapex", 4096]["time"], 100 * (stored - previous) / previous)
    lines += ["", "## RA passport and verification", "",
              "CPU: AMD EPYC 4344P, RAM archives, pinned core(s). All full decoded SHA-256 values match the original corpus. The 1,000 offset-list and decoded-range SHA-256 values "
              "match the retained default-profile measurements. CPU A/A and foreign-process boundary gates are identical. "
              "Failed A/A and loaded cells retain their raw evidence and have no accepted latency. The archive SHA-256 values are specific to this profile.", "",
              "| Corpus | RA archive SHA-256 |", "| --- | --- |"]
    lines += [f"| {corpus} | `{digest}` |" for corpus, digest, _ in identities]
    if size_control is None:
        candidate = cpu_paths[0].parent / "default-size-control.json"
        size_control = candidate if candidate.is_file() else None
    if size_control:
        control, control_build = load_size_control(size_control)
        control_binaries = {line.split()[0] for line in control_build if re.fullmatch(r"[0-9a-f]{64}  (?:.*/)?aceapex", line)}
        require(encoder_binaries == control_binaries and len(encoder_binaries) == 1, "same-head size-control encoder binary differs")
        lines += ["", "## Same-source size control", "",
                  "Default level 12 (1 MiB blocks) and --ra level 12 (64 KiB blocks) encoded the identical inputs with one writer at the same source revision. "
                  "This control isolates the stored-size difference for the selected flags and source. No default-profile timing was recorded at this revision.", "",
                  "| Corpus | Same-source default B | Default SHA-256 | RA B | RA increase % |", "| --- | ---: | --- | ---: | ---: |"]
        for corpus, _, size in identities:
            default = control[corpus]
            before = default["archive_bytes"]
            lines.append(f"| {corpus} | {before:,} | `{default['archive_sha256']}` | {size:,} | {100 * (size - before) / before:+.3f} |")
    (chr_p50, chr_p99), chr_growth = forecasts["chr1.fa"]
    _, fastq_growth = forecasts["clean.fastq"]
    hit = lambda passed: "HIT" if passed else "MISS"
    numeric = lambda value: isinstance(value, (int, float))
    chr_joint = hit(chr_p50 < 70 and chr_growth < 1) if numeric(chr_p50) else "INCONCLUSIVE"
    chr_tail = hit(chr_p99 < 120) if numeric(chr_p99) else "INCONCLUSIVE"
    lines += ["", "## Preregistered predictions", "",
              f"- Coordinator point forecast, chr1 4 KiB p50 about 49 µs and size about +0.43%: observed {metric(chr_p50)} µs, "
              f"{chr_growth:+.3f}% versus the original v2.9.2 snapshot; the same-source control above isolates the size effect when available.",
              f"- HW P80: chr1 p50 <70 µs and original-snapshot stored-byte increase <1%: {chr_joint}.",
              f"- HW P70: chr1 p99 <120 µs: {metric(chr_p99)} µs, {chr_tail}.",
              f"- HW P75: FASTQ stored-byte increase >1% versus the original snapshot: {fastq_growth:+.3f}%, {hit(fastq_growth > 1)}."]
    links = ["[Preregistration](CALIBRATION.md)"]
    for path, retry_paths in zip(cpu_paths, retries):
        links.extend(f"[{receipt.name}]({receipt.name})" for receipt in (path, *retry_paths))
    if size_control:
        links.append(f"[Same-source size-control passport]({size_control.name})")
    lines += ["", " · ".join(links)]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-dir", type=Path, required=True)
    parser.add_argument("--cpu-chr1", type=Path, required=True)
    parser.add_argument("--cpu-fastq", type=Path, required=True)
    parser.add_argument("--cpu-chr1-retry", type=Path, action="append", default=[])
    parser.add_argument("--cpu-fastq-retry", type=Path, action="append", default=[])
    parser.add_argument("--default-size-control", type=Path, help="optional same-source default-profile archive passports")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(render((args.cpu_chr1, args.cpu_fastq), args.baseline_dir,
                                  (args.cpu_chr1_retry, args.cpu_fastq_retry), args.default_size_control), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
