#!/usr/bin/env python3
"""Render the single genomics table from independently verified timing receipts."""

import argparse
import json
import math
from pathlib import Path
import statistics

from verify_gpu_receipt import CODEC_SHA, INPUTS, verify


CPU_CODECS = ("aceapex", "bgzf", "zstd")
GPU_CODECS = ("aceapex", "nvcomp-zstd", "nvcomp-lz4", "nvcomp-ans")
ROW_NAMES = {"aceapex": "ACEAPEX v2 / 12", "bgzf": "BGZF / 3", "zstd": "Zstd-seekable / 3",
             "nvcomp-zstd": "nvCOMP Zstd", "nvcomp-lz4": "nvCOMP LZ4", "nvcomp-ans": "nvCOMP ANS"}
WIDTHS = (4096, 65536)
THREADS = (1, 16)
ORDER = "ABBAAB"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def aa_gap(values):
    arms = [statistics.median(value for arm, value in zip(ORDER, values) if arm == label) for label in "AB"]
    return 100 * abs(arms[0] - arms[1]) / min(arms)


def nearest99(values):
    return sorted(values)[math.ceil(len(values) * .99) - 1]


def cpu_receipt(path, corpus):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    passport = rows[0]
    require(passport["type"] == "passport" and passport["stage"] == "time" and rows[-1]["type"] == "complete",
            f"{corpus}: incomplete timed CPU receipt")
    require(passport["input_sha256"] == INPUTS[corpus] and passport["input_bytes"] > 0 and
            passport["cpu_capacity"] >= 16 and any(CODEC_SHA in s for s in passport["build"]), f"{corpus}: CPU passport mismatch")
    archives = passport["archive_metadata"]
    require(set(archives) == set(CPU_CODECS) and archives["aceapex"]["format_version"] == 2, f"{corpus}: incorrect codec set")
    full, section = {}, {}
    for row in rows[1:-1]:
        codec = row["codec"]
        require(codec in archives and row["archive_sha256"] == archives[codec]["archive_sha256"], "CPU archive mismatch")
        require(row["order"] == ORDER, "CPU control order mismatch")
        if row["type"] == "full":
            threads = row["threads"]
            require(threads in THREADS and len(row["pinned_cpus"]) == threads and (codec, threads) not in full,
                    "CPU worker count/identity mismatch")
            require(row["output_sha256"] == INPUTS[corpus], "CPU full SHA mismatch")
            samples = row["samples"]
            require(len(samples) == len(ORDER) and all(t >= 1e9 and n >= 1 for t, n in samples), "CPU full sample mismatch")
            values = [t/n for t,n in samples]
            limit = 2 if threads == 1 else 5
            passed = aa_gap(values) <= limit
            require(passed == row["aa_pass"], "CPU full A/A flag mismatch")
            require(type(row["load_pass"]) is bool, "CPU load gate missing")
            full[codec, threads] = (statistics.median(values) / 1e6 if passed else None) if row["load_pass"] else "LOADED"
        else:
            width = row["length"]
            require(row["type"] == "section" and width in WIDTHS and row["requests"] == 1000 and
                    len(row["pinned_cpus"]) == 1 and (codec,width) not in section, "CPU section geometry mismatch")
            samples = row["samples_ns"]
            require(len(samples) == len(ORDER) and all(len(batch) == 1000 and min(batch) > 0 for batch in samples),
                    "CPU section sample mismatch")
            values = ([statistics.median(batch) for batch in samples], [nearest99(batch) for batch in samples])
            accepted = tuple(aa_gap(value) <= 2 for value in values)
            require(accepted == (row["aa_p50_pass"], row["aa_p99_pass"]), "CPU section A/A flag mismatch")
            require(type(row["load_pass"]) is bool, "CPU section load gate missing")
            section[codec,width] = {"time": tuple((statistics.median(value)/1000 if ok else None) if row["load_pass"] else "LOADED" for value,ok in zip(values,accepted)),
                                    "sha": row["output_sha256"], "trace": row["trace_sha256"]}
    require(set(full) == {(codec,t) for codec in CPU_CODECS for t in THREADS} and
            set(section) == {(codec,w) for codec in CPU_CODECS for w in WIDTHS}, f"{corpus}: missing CPU cells")
    for width in WIDTHS:
        require(len({(section[codec,width]["sha"],section[codec,width]["trace"]) for codec in CPU_CODECS}) == 1,
                f"{corpus}: readers disagreed on section bytes or offsets")
    return passport, full, section


def metric(ms):
    if ms is None:
        return "A/A FAIL"
    return ms if isinstance(ms, str) else f"{ms:.3f}"


def pair(values):
    return " / ".join(metric(value) for value in values)


def render(cpu_paths, gpu):
    by_gpu = {(row["corpus"],row["path"]): row for row in gpu["rows"]}
    lines = ["# Genomic storage, CPU and NVIDIA H100 · HW-TRUNK-GPU-1", "",
             "One SHA-256-identified ACEAPEX v2 archive per corpus was tested on both machines. "
             "Full decode is in milliseconds. Section p50 / p99 is in microseconds. Stored bytes include the required indexes. "
             "`A/A FAIL` or `LOADED` withholds the affected timing and `N/S` marks an unavailable path in this test.", "",
             "| Corpus | Codec | Stored B | Stored % | CPU full t1 ms | CPU full t16 ms | H100 full VRAM ms | H100 H2D + decode ms | CPU 4 KiB µs | CPU 64 KiB µs | H100 4 KiB µs | H100 64 KiB µs |",
             "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- |"]
    identities = []
    for corpus,path in zip(INPUTS,cpu_paths):
        passport,full,section = cpu_receipt(path,corpus)
        archives,raw = passport["archive_metadata"],passport["input_bytes"]
        ace_gpu = by_gpu[corpus,"aceapex-vram"]
        require(ace_gpu["raw_bytes"] == raw and ace_gpu["archive_sha256"] == archives["aceapex"]["archive_sha256"] and
                ace_gpu["stored_bytes"] == archives["aceapex"]["archive_bytes"] and archives["aceapex"]["index_bytes"] == 0,
                f"{corpus}: CPU and GPU did not use the same archive")
        for width in WIDTHS:
            require(by_gpu[corpus,f"aceapex-range-{width}"]["output_sha256"] == section["aceapex",width]["sha"],
                    f"{corpus}: CPU and GPU section SHA differs")
        identities.append((corpus,raw,INPUTS[corpus],ace_gpu["archive_sha256"]))
        for codec,label in ROW_NAMES.items():
            cpu = codec in CPU_CODECS
            device = codec in GPU_CODECS
            size = archives[codec]["archive_bytes"] + archives[codec]["index_bytes"] if cpu else by_gpu[corpus,f"{codec}-vram"]["stored_bytes"]
            gpu_full = [by_gpu[corpus,f"{codec}-{mode}"] for mode in ("vram","pinned-h2d-decode")] if device else []
            full_gpu = [metric(row["p50_ms"] if row["p50_accepted"] else None) for row in gpu_full] if device else ["N/S"] * 2
            gpu_sections = [by_gpu[corpus,f"aceapex-range-{w}"] for w in WIDTHS] if codec == "aceapex" else []
            range_gpu = [pair(tuple(row[f"p{q}_ms"]*1000 if row[f"p{q}_accepted"] else None for q in (50,99))) for row in gpu_sections] if gpu_sections else ["N/S"]*2
            fields = [corpus,label,f"{size:,}",f"{100*size/raw:.3f}"]
            fields += [metric(full[codec,t]) for t in THREADS] if cpu else ["N/S"]*2
            fields += full_gpu
            fields += [pair(section[codec,w]["time"]) for w in WIDTHS] if cpu else ["N/S"]*2
            fields += range_gpu
            lines.append("| " + " | ".join(fields) + " |")
    lines += ["", "## Passport and verification", "",
              f"ACEAPEX 2.9.2 `{CODEC_SHA}`, default v2 level 12, one encoder thread. CPU uses RAM archives on ace-core and a 16-logical-CPU affinity for t16. GPU uses the stock H100 library and nvCOMP 5.3.0.16 with the pinned build. Full GPU rows use prebuilt plans and resident input or pinned host-to-device copy plus decode. Section readers reuse their initialized handles and use the same 1,000 offsets per read length, including both endpoints.",
              "BGZF uses level 3 and the .gzi index. Zstd-seekable uses level 3, 64 KiB checksummed independent frames, and an external frame dispatcher for t16. nvCOMP batch entries include a benchmark container with padding and its index. Timing does not include SHA-256 verification. Each full decode and section has a recorded output digest. CPU/GPU timings have distinct hardware passports.",
              "", "| Corpus | Input B | Input SHA-256 | ACEAPEX archive SHA-256 (CPU = H100) |", "| --- | ---: | --- | --- |"]
    lines += [f"| {corpus} | {raw:,} | `{digest}` | `{archive}` |" for corpus,raw,digest,archive in identities]
    lines += ["", f"RunPod controller upper compute estimate USD {gpu['compute_cost_upper_estimate_usd']:.2f}. Provider deletion confirmed.", "",
              "[CPU chr1 receipt](cpu-chr1.jsonl) · [CPU FASTQ receipt](cpu-fastq.jsonl) · [GPU receipt](receipt.tar.gz) · [GPU lifecycle](lifecycle.json) · [Preregistration](CALIBRATION.md)", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu-chr1", required=True, type=Path)
    parser.add_argument("--cpu-fastq", required=True, type=Path)
    parser.add_argument("--gpu-receipt", required=True, type=Path)
    parser.add_argument("--lifecycle", required=True, type=Path)
    parser.add_argument("--benchmark-sha", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    gpu = verify(args.gpu_receipt,args.lifecycle,args.benchmark_sha)
    args.output.write_text(render((args.cpu_chr1,args.cpu_fastq),gpu),encoding="utf-8")


if __name__ == "__main__":
    main()
