#!/usr/bin/env python3
"""Render the audited H100 profile matrix from the allowlisted public receipt."""

import argparse
from pathlib import Path
import re

from verify_gpu3 import (ACE_FULL, BLOCKS, ENCODERS, INPUTS, INPUT_BYTES, PROFILES,
                         load_json, public_json_text, require, summarize)


NVCOMP = ("nvcomp-zstd", "nvcomp-lz4", "nvcomp-ans")
NAMES = {"zstd_1m": "ACEAPEX 12 default", "zstd_64k": "ACEAPEX 12 --ra",
         "zstd_16k": "ACEAPEX 12 tuned zstd", "open_1m": "ACEAPEX 12 open",
         "open_64k": "ACEAPEX 12 --ra-gpu", "open_16k": "ACEAPEX 12 tuned open",
         "nvcomp-zstd": "nvCOMP Zstd", "nvcomp-lz4": "nvCOMP LZ4", "nvcomp-ans": "nvCOMP ANS"}


def md_row(fields):
    return "| " + " | ".join(str(field) for field in fields) + " |"


def metric(row, quantile=50):
    return row[f"p{quantile}_ms"] if row[f"p{quantile}_accepted"] else None


def number(value, suffix=""):
    return "A/A FAIL" if value is None else f"{value:.3f}{suffix}"


def p1(value, source):
    return f"[{value} · P1]({source})"


def timing(row, source):
    value = metric(row)
    return p1(number(value), source) if value is not None else "A/A FAIL"


def range_timing(row, source):
    values = (metric(row), metric(row, 99))
    text = " / ".join(number(value) for value in values)
    return p1(text, source) if any(value is not None for value in values) else text


def receipt_links(record, public_name, public_text=None):
    """Use canonical pretty JSON so that every P1 link identifies its actual row."""
    canonical = public_json_text(record)
    require(public_text is None or public_text == canonical, "public receipt differs from canonical JSON formatting")
    archives, timings, mutations = {}, {}, {}
    corpus = profile = None
    for line, text in enumerate(canonical.splitlines(), 1):
        source = f"{public_name}#L{line}"
        found = re.fullmatch(r'    "(chr1\.fa|clean\.fastq)": \{', text)
        if found:
            corpus, profile = found[1], None
        found = re.fullmatch(r'        "((?:zstd|open)_(?:1m|64k|16k))": \{', text)
        if found:
            profile = found[1]
        if corpus and profile and re.fullmatch(r'            "archive_bytes": \d+,?', text):
            archives[corpus, profile] = source
        if corpus and profile and text == '          "mutations": [':
            mutations[corpus, profile] = source
        found = re.fullmatch(r'\s+"path": "([a-z0-9-]+)",?', text)
        if corpus and found:
            path = found[1]
            kind = "-".join(path.split("-")[:2]) if path.startswith("nvcomp-") else profile
            key = (corpus, kind, path)
            require(key not in timings, "duplicate timing line in public receipt")
            timings[key] = source
    require(len(archives) == len(mutations) == 12 and len(timings) == 84,
            "public receipt line inventory differs")
    for corpus in INPUTS:
        for profile in NVCOMP:
            archives[corpus, profile] = timings[corpus, profile, profile + "-vram"]
    return archives, timings, mutations


def verdict(values, predicate):
    if any(value is None for value in values):
        return "INCONCLUSIVE"
    return "HIT" if predicate(*values) else "MISS"


def in_band(value, lo, hi):
    return lo <= value <= hi


def predictions(by, record):
    def full(corpus, profile, checked, boundary="vram"):
        return metric(by[corpus, profile, f"aceapex-{boundary}-{'verified' if checked else 'unverified'}"])

    def region(profile, quantile=50):
        return metric(by["chr1.fa", profile, "aceapex-range-4096"], quantile)

    def pair(values):
        return " / ".join(number(value) for value in values)

    chr_zstd = (full("chr1.fa", "zstd_1m", False), full("chr1.fa", "zstd_1m", True))
    chr_open = (full("chr1.fa", "open_64k", False), full("chr1.fa", "open_64k", True))
    range_profiles = ("zstd_1m", "zstd_64k", "open_64k", "open_16k")
    ranges = tuple(region(profile) for profile in range_profiles)
    bands = ((4, 7), (.5, 1.2), (.25, .5), (.2, .4))
    fastq_ms = [full("clean.fastq", profile, True) for profile in PROFILES]
    fastq_rates = tuple(INPUT_BYTES["clean.fastq"] / (value * 1_000_000) if value is not None else None
                        for value in fastq_ms)
    fastq_text = ", ".join(f"{profile} {number(value)}" for profile, value in zip(PROFILES, fastq_rates))
    profiles = record["corpora"]["chr1.fa"]["profiles"]
    default_bytes = profiles["zstd_1m"]["archive"]["archive_bytes"]
    ra_gpu_bytes = profiles["open_64k"]["archive"]["archive_bytes"]
    size_increase = (ra_gpu_bytes - default_bytes) / default_bytes * 100

    rows = [
        ("Coordinator 65%", "chr1 zstd 1 MiB resident 9–14 ms no-verify / 16–21 ms checked",
         pair(chr_zstd), verdict(chr_zstd, lambda a, b: in_band(a, 9, 14) and in_band(b, 16, 21))),
        ("Coordinator 55%", "chr1 open 64 KiB resident no-verify 2.5–4.5 ms", number(chr_open[0]),
         verdict(chr_open[:1], lambda a: in_band(a, 2.5, 4.5))),
        ("Coordinator 65%", "chr1 open 64 KiB resident checked 9–12 ms", number(chr_open[1]),
         verdict(chr_open[1:], lambda a: in_band(a, 9, 12))),
        ("Coordinator 55%", "chr1 4 KiB p50 bands: zstd 1 MiB 4–7, zstd 64 KiB 0.5–1.2, open 64 KiB 0.25–0.5, open 16 KiB 0.2–0.4 ms",
         pair(ranges), verdict(ranges, lambda *values: all(in_band(v, *bounds) for v, bounds in zip(values, bands)))),
        ("Coordinator 85%", "FASTQ checked resident throughput ≤35 GB/s in every profile",
         fastq_text, verdict(fastq_rates, lambda *rates: max(rates) <= 35)),
        ("HW 70%", "chr1 zstd 1 MiB resident no-verify 10–16 ms and checked ≥5 ms slower", pair(chr_zstd),
         verdict(chr_zstd, lambda a, b: in_band(a, 10, 16) and b - a >= 5)),
        ("HW 65%", "chr1 open 64 KiB resident no-verify 2.5–5.0 ms", number(chr_open[0]),
         verdict(chr_open[:1], lambda a: in_band(a, 2.5, 5))),
        ("HW 80%", "chr1 open 64 KiB 4 KiB region p50 <1 ms", number(region("open_64k")),
         verdict((region("open_64k"),), lambda a: a < 1)),
        ("HW 60%", "chr1 open 64 KiB 4 KiB region p99 <1.5 ms", number(region("open_64k", 99)),
         verdict((region("open_64k", 99),), lambda a: a < 1.5)),
        ("HW 65%", "chr1 zstd 1 MiB 4 KiB region p50 >4 ms", number(region("zstd_1m")),
         verdict((region("zstd_1m"),), lambda a: a > 4)),
        ("HW 75%", "FASTQ checked resident throughput ≤35 GB/s in every profile",
         fastq_text, verdict(fastq_rates, lambda *rates: max(rates) <= 35)),
        ("HW 70%", "chr1 --ra-gpu stored bytes >3% above same-run default", f"{size_increase:+.3f}%",
         "HIT" if 100 * (ra_gpu_bytes - default_bytes) > 3 * default_bytes else "MISS"),
    ]
    lines = ["## Preregistered predictions", "",
             "Thresholds are evaluated against unrounded accepted timings and exact stored bytes. "
             "The resident FASTQ throughput is computed as original bytes divided by elapsed time, in decimal GB/s. "
             "A rejected timing makes its prediction inconclusive. The joint four-profile latency forecast uses p50; p99 is reported separately in the main table.", "",
             "| Forecast | Registered target | Observed (P1) | Verdict |", "| --- | --- | --- | --- |"]
    lines.extend(md_row(row) for row in rows)
    lines += ["", "### chr1 H2D addition (Coordinator 70%, 1.2–2.5 ms)", "",
              "The registered addition does not name one profile or verification mode. Every measured boundary below is evaluated; no single favorable cell is selected. "
              "The difference is between the accepted medians of the complete H2D+decode and resident paths.", "",
              "| Profile | No-verify addition ms | Band verdict | Checked addition ms | Band verdict |",
              "| --- | ---: | --- | ---: | --- |"]
    for profile in PROFILES:
        fields = [profile]
        for checked in (False, True):
            vram = full("chr1.fa", profile, checked)
            h2d = full("chr1.fa", profile, checked, "pinned-h2d-decode")
            delta = h2d - vram if vram is not None and h2d is not None else None
            fields += [number(delta), verdict((delta,), lambda a: in_band(a, 1.2, 2.5))]
        lines.append(md_row(fields))
    return lines


def passport(record, public_name):
    p = record["passport"]
    life = record["lifecycle"]

    def escaped(value):
        if value is None:
            return "unavailable"
        text = str(value)
        require("\n" not in text and "\r" not in text and "`" not in text and "|" not in text,
                "unsafe public passport text")
        return f"`{text}`"

    require(p["encoder_threads"] == 1 and p["nvcomp_chunk_bytes"] == 65536 and p["gpu_architecture"] == "sm_90",
            "public build or comparator geometry differs")
    clocks = p.get("end_clocks_mhz") or {}
    lines = ["## Measurement passport", "",
             f"Benchmark source `{record['benchmark_sha']}`, ACEAPEX source `{record['codec_sha']}` (build version {escaped(p['aceapex_version'])}), "
             f"private receipt SHA-256 `{record['receipt_sha256']}`. One H100 run; UTC {escaped(p['start_utc'])} to {escaped(p['end_utc'])}.", "",
             "| Field | Observed |", "| --- | --- |"]
    fields = (("GPU / driver", f"{escaped(p['gpu_model'])} / {escaped(p['driver_version'])}"),
              ("GPU memory, MiB", escaped(p["memory_mib"])),
              ("Max SM / memory clock, MHz", f"{escaped(p.get('max_sm_mhz'))} / {escaped(p.get('max_memory_mhz'))}"),
              ("End SM / memory clock, MHz", f"{escaped(clocks.get('sm'))} / {escaped(clocks.get('memory'))}"),
              ("GPU power limit, W", escaped(p.get("power_limit_w"))),
              ("CPU / architecture / logical CPUs", f"{escaped(p['cpu_model'])} / {escaped(p['cpu_architecture'])} / {escaped(p['cpu_logical_count'])}"),
              ("Host kernel", escaped(p["kernel"])),
              ("Host allowed CPUs / cgroup cpu.max", f"{escaped(p['cpu_allowed_list'])} / {escaped(p['cpu_max'])}"),
              ("Compiler / CUDA compiler / target", f"{escaped(p['compiler_version'])} / {escaped(p['cuda_compiler_version'])} / {escaped(p['gpu_architecture'])}"),
              ("Encoder Zstd source", escaped(p["encoder_zstd_commit"])),
              ("System Zstd / OpenSSL", f"{escaped(p['system_zstd_version'])} / {escaped(p['system_openssl_version'])}"),
              ("nvCOMP / chunk bytes", f"{escaped(p['nvcomp_version'])} / {p['nvcomp_chunk_bytes']:,}"),
              ("RunPod rate / controller elapsed", f"USD {life['compute_rate_usd_h']:.3f}/h / {life['controller_elapsed_s']:.3f} s"),
              ("Compute cost upper estimate / deletion", f"USD {life['compute_cost_upper_estimate_usd']:.6f} / confirmed"))
    lines.extend(md_row(row) for row in fields)
    lines += ["", "| Corpus | Input bytes | Input SHA-256 |", "| --- | ---: | --- |"]
    lines.extend(md_row((corpus, f"{INPUT_BYTES[corpus]:,}", f"`{INPUTS[corpus]}`")) for corpus in INPUTS)
    lines += ["", "One encoder thread for all ACEAPEX archives. Exact encoder commands by profile:", "",
              "| Profile | Flags |", "| --- | --- |"]
    lines.extend(md_row((name, escaped(ENCODERS[name]))) for name in PROFILES)
    lines.extend(["", "Build and plan flags:", ""])
    lines.extend(f"- {escaped(flag)}" for flag in p["build_flags"])
    lines += ["", "Actual expanded compiler and linker flags from the measured build (`<build>` denotes its temporary build root):", ""]
    lines.extend(f"- {escaped(flag)}" for flag in p["resolved_compile_flags"])
    lines += ["", f"Binary and harness SHA-256 values, every archive SHA-256, output SHA-256, raw timing sample, A/A input, stream geometry, and scratch allocation are in the [P1 public receipt]({public_name}). "
              "The allowlisted projection has the numeric and cryptographic evidence. Raw controller and worker logs are retained privately."]
    return lines


def render(record, public_name="gpu-public.json", benchmark_sha=None, public_text=None):
    require(re.fullmatch(r"[A-Za-z0-9_.-]+", public_name), "invalid receipt link")
    accepted = summarize(record, benchmark_sha)
    by = {(row["corpus"], row["profile"], row["path"]): row for row in accepted["rows"]}
    archives, timings, mutations = receipt_links(record, public_name, public_text)
    lines = ["# HW-TRUNK-GPU-3 — H100 full and regional decode", "",
             "One pinned PR #135 source and one H100 session, on the pinned chr1 and FASTQ inputs. Six ACEAPEX v2 profiles use the same stored archive for CPU and GPU restoration. "
             "The earlier CPU/H100 and CPU `--ra` tables are separate historical snapshots.", "",
             "Full decode columns are median milliseconds. Both region columns give p50 / p99 in milliseconds. Stored bytes include the full required archive and container index. "
             "`A/A FAIL` withholds the affected metric, and `N/S` denotes a mode outside this harness. Every accepted numeric comparison cell is linked to its P1 receipt.", "",
             "ACEAPEX checked full decode uses `flags=0`; no-verify uses `NO_VERIFY=2`. The nvCOMP full rows use the no-global-check comparison columns (same timing boundary and an external byte oracle); no separate checked nvCOMP mode was measured. "
             "For ACEAPEX, prebuilt plans and resident input are outside the VRAM timer; the H2D+decode timer includes the pinned archive transfer. "
             "The native range API has its own fixed integrity behavior without a global XXH3 mode switch, with synchronized completion and external byte verification. No checked/unchecked range pair is inferred. "
             "The comparators' full-output verification also occurs outside the timed call. nvCOMP batch entries include independent 64 KiB chunks and their indexed container overhead.", "",
             "| Corpus | Codec / profile | Block | Stored B | Stored % | VRAM checked ms | VRAM no global check ms | H2D+decode checked ms | H2D+decode no global check ms | 4 KiB p50 / p99 ms | 64 KiB p50 / p99 ms |",
             "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |"]
    for corpus in INPUTS:
        for profile in (*PROFILES, *NVCOMP):
            if profile in PROFILES:
                stored = record["corpora"][corpus]["profiles"][profile]["archive"]["archive_bytes"]
                block = BLOCKS[profile.split("_")[1]]
                times = [timing(by[corpus, profile, path], timings[corpus, profile, path]) for path in ACE_FULL]
                range_paths = ("aceapex-range-4096", "aceapex-range-65536")
                ranges = [range_timing(by[corpus, profile, path], timings[corpus, profile, path]) for path in range_paths]
            else:
                stored = by[corpus, profile, profile + "-vram"]["stored_bytes"]
                block = 65536
                paths = (profile + "-vram", profile + "-pinned-h2d-decode")
                times = ["N/S", timing(by[corpus, profile, paths[0]], timings[corpus, profile, paths[0]]),
                         "N/S", timing(by[corpus, profile, paths[1]], timings[corpus, profile, paths[1]])]
                ranges = ["N/S", "N/S"]
            label = "1 MiB" if block == 1048576 else f"{block // 1024} KiB"
            source = archives[corpus, profile]
            lines.append(md_row((corpus, NAMES[profile], label, p1(f"{stored:,}", source), p1(f"{stored / INPUT_BYTES[corpus] * 100:.3f}", source),
                                 *times, *ranges)))

    failures = [(r, q) for r in accepted["rows"] for q in (50, 99)
                if f"p{q}_accepted" in r and not r[f"p{q}_accepted"]]
    total = sum(f"p{q}_accepted" in r for r in accepted["rows"] for q in (50, 99))
    lines += ["", "## Correctness, A/A and corruption", "",
              "The receipt gates verify all 12 ACEAPEX CPU/GPU archive identities, full output digests and byte-exact range hashes, the post-GPU archive recheck, six GPU smoke profiles and three nvCOMP smoke paths in both timing boundaries. "
              f"All 84 timing paths restored the required bytes on valid input. A/A accepts {total - len(failures)}/{total} timing estimators.", "",
              "Full decode has ten samples (five per A/A arm); each region path has two passes over the same 1,000 offsets, including both endpoints. "
              "The region p50 is the pooled median and p99 is the pooled nearest-rank 99th percentile. A/A compares the corresponding two arm estimators with a 5% limit and uses unrounded samples. "
              "p50 and p99 are gated independently; rejected quantiles remain in the public raw samples."]
    if failures:
        lines += ["", "| Corpus | Profile | Path | Withheld estimator | A/A gap % |",
                  "| --- | --- | --- | --- | ---: |"]
        lines.extend(md_row((row["corpus"], row["profile"], row["path"], f"p{q}",
                             p1(f"{row[f'aa_p{q}_pct']:.3f}", timings[row["corpus"], row["profile"], row["path"]])))
                     for row, q in failures)
    lines += ["", "### Corruption controls", "",
              "For each of 12 ACEAPEX archives, 22 registered mutations exercise magic, the XXH3 field and 20 payload locations. "
              "A checked path must reject or return the original data. NO_VERIFY is a diagnostic: wrong bytes on damaged input are recorded and make no valid-input timing claim. "
              "The two header controls distinguish plan validation from the checked XXH3 path.", "",
              "| Corpus | Profile | Checked plan rejected | Checked status rejected | Checked identical | Checked wrong bytes | NO_VERIFY plan rejected | NO_VERIFY status rejected | NO_VERIFY identical | NO_VERIFY wrong bytes |",
              "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for result in accepted["corruption"]:
        fields = [result["corpus"], result["profile"]]
        source = mutations[result["corpus"], result["profile"]]
        fields.extend(p1(result[mode].get(outcome, 0), source) for mode in ("verified", "unverified")
                      for outcome in ("plan_rejected", "status_rejected", "identical", "wrong_bytes"))
        lines.append(md_row(fields))
    lines += [""] + predictions(by, record) + [""] + passport(record, public_name)
    lines += ["", f"[Preregistration and prediction thresholds](CALIBRATION.md) · [Numeric receipt and source identities]({public_name})", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("public", type=Path, help="allowlisted verify_gpu3 public projection")
    parser.add_argument("output", type=Path)
    parser.add_argument("--benchmark-sha")
    args = parser.parse_args()
    text = args.public.read_text(encoding="utf-8")
    record = load_json(text)
    args.output.write_text(render(record, args.public.name, args.benchmark_sha, text), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
