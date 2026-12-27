#!/usr/bin/env python3
"""Render the single genomics table from independently verified timing receipts."""

import argparse
import json
import math
from pathlib import Path
import statistics

from verify_gpu_receipt import CODEC_SHA, INPUTS, verify_public


CPU_CODECS = ("aceapex", "bgzf", "zstd")
GPU_CODECS = ("aceapex", "nvcomp-zstd", "nvcomp-lz4", "nvcomp-ans")
ROW_NAMES = {"aceapex": "ACEAPEX v2 / 12", "bgzf": "BGZF / 3", "zstd": "Zstd-seekable / 3",
             "nvcomp-zstd": "nvCOMP Zstd", "nvcomp-lz4": "nvCOMP LZ4", "nvcomp-ans": "nvCOMP ANS"}
WIDTHS = (4096, 65536)
THREADS = (1, 16)
ORDER = "ABBAAB"
INPUT_BYTES = {"chr1.fa": 253935557, "clean.fastq": 1339040170}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def aa_gap(values):
    arms = [statistics.median(value for arm, value in zip(ORDER, values) if arm == label) for label in "AB"]
    return 100 * abs(arms[0] - arms[1]) / min(arms)


def nearest99(values):
    return sorted(values)[math.ceil(len(values) * .99) - 1]


def load_accepted(row):
    expected = not (row["begin"]["concurrent_cpu_gt10"] or row["end"]["concurrent_cpu_gt10"])
    require(type(row["load_pass"]) is bool and row["load_pass"] == expected, "CPU load gate mismatch")
    return expected


def load_cpu_receipt(path, corpus):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    passport = rows[0]
    require(passport["type"] == "passport" and passport["stage"] == "time" and rows[-1]["type"] == "complete",
            f"{corpus}: incomplete timed CPU receipt")
    require(passport["input_sha256"] == INPUTS[corpus] and passport["input_bytes"] == INPUT_BYTES[corpus] and
            passport["cpu_capacity"] >= 16 and any(CODEC_SHA in s for s in passport["build"]), f"{corpus}: CPU passport mismatch")
    archives = passport["archive_metadata"]
    require(set(archives) == set(CPU_CODECS) and archives["aceapex"]["format_version"] == 2, f"{corpus}: incorrect codec set")
    return passport, rows[1:-1]


def audit_cpu_row(row, corpus, archives):
    codec = row["codec"]
    require(codec in archives and row["archive_sha256"] == archives[codec]["archive_sha256"], "CPU archive mismatch")
    require(row["order"] == ORDER, "CPU control order mismatch")
    clean = load_accepted(row)
    if row["type"] == "full":
        threads = row["threads"]
        require(threads in THREADS and len(row["pinned_cpus"]) == threads, "CPU worker count/identity mismatch")
        require(row["output_sha256"] == INPUTS[corpus], "CPU full SHA mismatch")
        samples = row["samples"]
        require(len(samples) == len(ORDER) and all(t >= 1e9 and n >= 1 for t, n in samples), "CPU full sample mismatch")
        values = [t/n for t,n in samples]
        limit = 2 if threads == 1 else 5
        passed = aa_gap(values) <= limit
        require(passed == row["aa_pass"], "CPU full A/A flag mismatch")
        metric_value = (statistics.median(values)/1e6 if passed else None) if clean else "LOADED"
        return ("full",codec,threads), metric_value, clean and passed
    width = row["length"]
    require(row["type"] == "section" and width in WIDTHS and row["requests"] == 1000 and
            len(row["pinned_cpus"]) == 1, "CPU section geometry mismatch")
    samples = row["samples_ns"]
    require(len(samples) == len(ORDER) and all(len(batch) == 1000 and min(batch) > 0 for batch in samples),
            "CPU section sample mismatch")
    values = ([statistics.median(batch) for batch in samples], [nearest99(batch) for batch in samples])
    accepted = tuple(aa_gap(value) <= 2 for value in values)
    require(accepted == (row["aa_p50_pass"], row["aa_p99_pass"]), "CPU section A/A flag mismatch")
    metric_value = {"time": tuple((statistics.median(value)/1000 if ok else None) if clean else "LOADED" for value,ok in zip(values,accepted)),
                    "sha": row["output_sha256"], "trace": row["trace_sha256"]}
    return ("section",codec,width), metric_value, clean and all(accepted)


def cpu_receipt(path, corpus, retries=()):
    passport, original = load_cpu_receipt(path,corpus)
    archives = passport["archive_metadata"]
    selected, original_rows, retry_counts = {}, {}, {}
    for row in original:
        key, value, passed = audit_cpu_row(row,corpus,archives)
        require(key not in original_rows, "duplicate CPU initial row")
        original_rows[key] = row
        selected[key] = (value,passed)
    for retry in retries:
        p, rows = load_cpu_receipt(retry,corpus)
        require(p["archive_metadata"] == archives and p["build"] == passport["build"] and
                p["config"] == passport["config"] and p["input_bytes"] == passport["input_bytes"], "retry changed CPU passport")
        require(all(p["harness_source_sha256"][name] == passport["harness_source_sha256"][name]
                    for name in ("cpu_bench.cpp","build_cpu.sh")), "retry changed timed native source or build")
        seen = set()
        for row in rows:
            key,value,passed = audit_cpu_row(row,corpus,archives)
            require(key in original_rows and key not in seen and not selected[key][1] and not original_rows[key]["load_pass"],
                    "retry repeated a clean or unregistered original cell")
            seen.add(key)
            orig = original_rows[key]
            require(all(orig.get(field) == row.get(field) for field in ("pinned_cpus","output_sha256","trace_sha256","archive_sha256")),
                    "retry changed pins, bytes, or offsets")
            retry_counts[key] = retry_counts.get(key,0) + 1
            require(retry_counts[key] <= 2, "retry exceeded preregistered budget")
            if passed:
                selected[key] = (value,True)
        require(set(p["selected_cells"]) == {":".join(str(x) for x in key) for key in seen}, "retry selected-cell inventory differs")
    full = {(codec,threads): value for (kind,codec,threads),(value,_) in selected.items() if kind == "full"}
    section = {(codec,width): value for (kind,codec,width),(value,_) in selected.items() if kind == "section"}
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


def scaling(a,b):
    return a/b if isinstance(a,(int,float)) and isinstance(b,(int,float)) else None


def render(cpu_paths, gpu, retries=((),())):
    by_gpu = {(row["corpus"],row["path"]): row for row in gpu["rows"]}
    lines = ["# Genomic storage, CPU and NVIDIA H100 · HW-TRUNK-GPU-1", "",
             "One SHA-256-identified ACEAPEX v2 archive per corpus was tested on both machines. "
             "Full decode is in milliseconds. Section p50 / p99 is in microseconds. Stored bytes include the required indexes. "
             "`A/A FAIL` or `LOADED` withholds the affected timing and `N/S` marks an unavailable path in this test.", "",
             "| Corpus | Codec | Stored B | Stored % | CPU full t1 ms | CPU full t16 ms | H100 full VRAM ms | H100 H2D + decode ms | CPU 4 KiB µs | CPU 64 KiB µs | H100 4 KiB µs | H100 64 KiB µs |",
             "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | --- |"]
    identities = []
    scratch = []
    forecasts = {}
    for corpus,path,retry_paths in zip(INPUTS,cpu_paths,retries):
        passport,full,section = cpu_receipt(path,corpus,retry_paths)
        archives,raw = passport["archive_metadata"],passport["input_bytes"]
        ace_gpu = by_gpu[corpus,"aceapex-vram"]
        require(ace_gpu["raw_bytes"] == raw and ace_gpu["archive_sha256"] == archives["aceapex"]["archive_sha256"] and
                ace_gpu["stored_bytes"] == archives["aceapex"]["archive_bytes"] and archives["aceapex"]["index_bytes"] == 0,
                f"{corpus}: CPU and GPU did not use the same archive")
        for width in WIDTHS:
            require(by_gpu[corpus,f"aceapex-range-{width}"]["output_sha256"] == section["aceapex",width]["sha"],
                    f"{corpus}: CPU and GPU section SHA differs")
        identities.append((corpus,raw,INPUTS[corpus],ace_gpu["archive_sha256"]))
        scratch.append((corpus,ace_gpu["temp_bytes"],by_gpu[corpus,"aceapex-range-4096"]["temp_bytes"]))
        forecasts[corpus] = {"scaling": scaling(full["aceapex",1],full["aceapex",16]),
                             "range_p99": (section["aceapex",4096]["time"][1],section["bgzf",4096]["time"][1])}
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
              f"ACEAPEX 2.9.2 `{CODEC_SHA}`, default v2 level 12, one encoder thread. CPU uses RAM archives on ace-core (AMD EPYC 4344P, Linux 5.15.0-163-generic, schedutil governor) and a 16-logical-CPU affinity for t16. GPU uses NVIDIA H100 80GB HBM3, driver 595.112.07, stock library and nvCOMP 5.3.0.16 with the pinned build. Full GPU rows use prebuilt plans and resident input or pinned host-to-device copy plus decode. Section readers reuse their initialized handles and use the same 1,000 offsets per read length, including both endpoints.",
              "BGZF uses level 3 and the .gzi index. Zstd-seekable uses level 3, 64 KiB checksummed independent frames, and an external frame dispatcher for t16. nvCOMP batch entries include a benchmark container with padding and its index. Timing does not include SHA-256 verification. Each full decode and section has a recorded output digest. CPU/GPU timings have distinct hardware passports.",
              "ACEAPEX uses its checked CPU full-decode entry point with XXH3 in the timed calls. GPU full decode uses flags=0 in timed calls, with plan validation and a separate XXH3 check. The initial CPU harness is pinned at `035e2626ddcb07bbb90d6f6efe277ffef31acd16`; the selective retry adds the cell-selection option while preserving the native binary and archived inputs. Exact compiler flags and binary/source hashes are in the linked receipts.",
              "CPU A/A uses the smaller arm median as denominator (2% t1/sections, 5% t16), with per-cell foreign CPU boundary checks and corpus-start lock admission. GPU A/A uses the mean of the two arm estimators (5%). CPU section p50/p99 is the median across batches, GPU section p50/p99 is pooled across both repeats. Raw timing samples and control fields are in the receipts.",
              "", "| Corpus | Input B | Input SHA-256 | ACEAPEX archive SHA-256 (CPU = H100) |", "| --- | ---: | --- | --- |"]
    lines += [f"| {corpus} | {raw:,} | `{digest}` | `{archive}` |" for corpus,raw,digest,archive in identities]
    chr1 = forecasts["chr1.fa"]
    fastq = forecasts["clean.fastq"]
    smaller = all(by_gpu["chr1.fa","aceapex-vram"]["stored_bytes"] < by_gpu["chr1.fa",f"nvcomp-{codec}-vram"]["stored_bytes"] for codec in ("zstd","lz4"))
    gpu_reference = [by_gpu["chr1.fa",name+"-vram"] for name in ("aceapex","nvcomp-zstd","nvcomp-lz4")]
    slower = "HIT" if all(gpu_reference[0]["p50_ms"] > row["p50_ms"] for row in gpu_reference[1:]) else "MISS"
    if not all(row["p50_accepted"] for row in gpu_reference):
        slower = "INCONCLUSIVE"
    cpu_scale = (chr1['scaling'],fastq['scaling'])
    scale_text = (f"{'HIT' if min(cpu_scale) > 1 else 'MISS'}, measured {cpu_scale[0]:.3f}x and {cpu_scale[1]:.3f}x"
                  if all(value is not None for value in cpu_scale) else "INCONCLUSIVE")
    p99 = chr1['range_p99']
    range_text = (f"{'HIT' if p99[0] > p99[1] else 'MISS'}, {p99[0]:.3f} vs {p99[1]:.3f} µs"
                  if all(isinstance(value,(int,float)) for value in p99) else "INCONCLUSIVE")
    lines += ["", "## Preregistered predictions", "",
              f"- chr1 ACEAPEX is smaller than nvCOMP Zstd and LZ4 (75%): {'HIT' if smaller else 'MISS'}.",
              f"- chr1 GPU resident ACEAPEX decode is slower than nvCOMP Zstd and LZ4 (75%): {slower}.",
              f"- CPU t16 exceeds t1 on both corpora (80%): {scale_text}.",
              f"- chr1 ACEAPEX 4 KiB CPU p99 exceeds BGZF (65%): {range_text}."]
    lines += ["", "## Native GPU range boundary", "",
              "The pinned library selects the covering blocks and their stream-job segments for each request. The shared GPU schedule fixes all descriptor templates before executing those selected segments. Its range scratch allocation consists of the full plan scratch and the range window. No phase-by-phase timing was taken, so the cost of each stage remains unresolved.",
              "[Source: selection](https://github.com/yasha1971-coder/aceapex/blob/e2cb0463c30d6d3dcce7321cc0ac80f779a09b30/src/aceapex_gpu_plan.h#L405-L435) · [Source: fixups and selected execution](https://github.com/yasha1971-coder/aceapex/blob/e2cb0463c30d6d3dcce7321cc0ac80f779a09b30/src/aceapex_gpu_lib.cu#L204-L260)", ""]
    lines += [f"- {corpus}: {full:,} B whole-decode scratch, {region:,} B for a 4 KiB range." for corpus,full,region in scratch]
    if gpu["post_measurement_telemetry_warning"]:
        lines += ["", "The recorded worker returned status " + str(gpu["worker_status"]) + " after all decode rows, during its final GPU clock query. "
                  "The final memory-clock reading is unavailable. The exact original receipt and SHA-256 were retained. All output hashes, both archive identities, per-row A/A tests and the provider teardown independently passed the receipt audit."]
    lines += ["", "Four CPU cells in the initial series had an unrelated CPU process above 10% at a timing boundary. The preregistered selective retry retained the first clean A/A-passing measurement for each of those cells. All initial samples and retry samples are included; the other 20 CPU cells use the initial series.", "",
              f"RunPod controller upper compute estimate USD {gpu['compute_cost_upper_estimate_usd']:.2f}. Provider deletion confirmed.", "",
              "The public receipts preserve all recorded timing samples, control decisions and byte digests. Machine-identifying paths, process identities and unrelated runtime logs are excluded. The original GPU receipt SHA-256 is recorded in the public evidence.", "",
              "[CPU chr1 receipt](cpu-chr1.jsonl) · [CPU chr1 retry](cpu-chr1-retry1.jsonl) · [CPU FASTQ receipt](cpu-fastq.jsonl) · [CPU FASTQ retry](cpu-fastq-retry1.jsonl) · [GPU numeric receipt and lifecycle](gpu-public.json) · [Preregistration](CALIBRATION.md)", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cpu-chr1", required=True, type=Path)
    parser.add_argument("--cpu-fastq", required=True, type=Path)
    parser.add_argument("--cpu-chr1-retry", required=True, type=Path, action="append")
    parser.add_argument("--cpu-fastq-retry", required=True, type=Path, action="append")
    parser.add_argument("--gpu-public", required=True, type=Path)
    parser.add_argument("--benchmark-sha", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    gpu = verify_public(args.gpu_public,args.benchmark_sha)
    args.output.write_text(render((args.cpu_chr1,args.cpu_fastq),gpu,(args.cpu_chr1_retry,args.cpu_fastq_retry)),encoding="utf-8")


if __name__ == "__main__":
    main()
