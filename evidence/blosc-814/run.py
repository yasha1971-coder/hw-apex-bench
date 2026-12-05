#!/usr/bin/env python3
"""Seed-0 grid, same-host timing admission, and independent report reduction."""

import argparse
import csv
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import time


MIB = 1 << 20
SIZES = (1, 4, 16)
TYPES = (1, 2, 4, 8)
LEVELS = (1, 5, 9)
CODECS = ("lz4", "blosclz", "zstd")
BLOCKS = (0, 32, 64, 128, 256, 512)
FOCAL = (1, 2, 5, "lz4")
LOCK = "/run/lock/ovh-bench.lock"


def sha(path):
    digest = sha256()
    with path.open("rb") as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(data)
    return digest.hexdigest()


def dump(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")


def input_path(work, mib, size):
    return work / f"input-{mib}MiB-u{size}.bin"


def make_inputs(work):
    import numpy as np
    if np.__version__ != "1.26.4":
        raise ValueError(f"Expected NumPy 1.26.4, found {np.__version__}")
    values = np.cumsum(np.random.default_rng(0).integers(0, 3, 16 * MIB))
    reference = np.cumsum(np.random.default_rng(0).integers(0, 3, 2**19)).astype("<u2")
    if not np.array_equal(reference, values[:2**19].astype("<u2")):
        raise ValueError("Issue input does not match the grid prefix")
    hashes = {}
    for mib, size in product(SIZES, TYPES):
        file = input_path(work, mib, size)
        values[:mib * MIB // size].astype(f"<u{size}").tofile(file)
        hashes[file.name] = sha(file)
    dump(work / "inputs.json", hashes)


def command(work, cell, mode, prefix=None, input_override=None):
    mib, size, level, codec, kib = cell
    libraries = (work / "libraries").read_text().splitlines()
    return [str(work / "bench"), *libraries, str(input_override or input_path(work, mib, size)),
            str(size), str(level), codec, str(kib * 1024), mode, *([str(prefix)] if prefix else [])]


def bench(work, cell, mode, prefix=None, input_override=None):
    env = {key: val for key, val in os.environ.items() if not key.startswith("BLOSC")}
    run = subprocess.run(command(work, cell, mode, prefix, input_override), check=True,
                         capture_output=True, env=env, text=True, timeout=90)
    row = json.loads(run.stdout)
    if not row["restored_equal"]:
        raise ValueError("round trip failed")
    return row


def identity(work):
    hashes = json.loads((work / "inputs.json").read_text())
    if any(sha(work / filename) != digest for filename, digest in hashes.items()):
        raise ValueError("input digest mismatch")
    libraries = [Path(p) for p in (work / "libraries").read_text().splitlines()]
    return {"inputs": hashes, "binary": sha(work / "bench"), "libraries": [sha(path) for path in libraries]}


def controls(work):
    make_inputs(work)
    cases = {}
    findings = []
    for codec, expected in (("lz4", ["2.18", "2.52", "2.18"]), ("blosclz", ["1.95"] * 3)):
        default = bench(work, (1, 2, 5, codec, 0), "verify")
        fixed = bench(work, (1, 2, 5, codec, 256), "verify", work / f"{codec}-control-a")
        repeated = bench(work, (1, 2, 5, codec, 256), "verify", work / f"{codec}-control-b")
        a = [work / f"{codec}-control-a.v{n}" for n in (1, 2)]
        b = [work / f"{codec}-control-b.v{n}" for n in (1, 2)]
        same = fixed == repeated and all(x.read_bytes() == y.read_bytes() for x, y in zip(a, b))
        ratios = [f"{MIB / count:.2f}" for count in (*default["bytes"], fixed["bytes"][1])]
        cases[codec] = {"default": default, "fixed": fixed, "ratios": ratios, "expected_ratios": expected,
                        "repeat_equal": same, "chunk_sha256": [sha(path) for path in a]}
        if not same or ratios != expected or default["actual_block"] != [262144, 131072]:
            findings.append(f"{codec}: expected ratios {expected} and default blocks 256/128 KiB; observed {ratios} and {default['actual_block']}, deterministic={same}")

    original = bytearray(input_path(work, 1, 2).read_bytes())
    original[0] ^= 1
    changed = work / "changed.bin"
    changed.write_bytes(original)
    bench(work, (*FOCAL, 256), "verify", work / "changed", changed)
    detected = all((work / f"changed.v{n}").read_bytes() != (work / f"lz4-control-a.v{n}").read_bytes() for n in (1, 2))
    if not detected:
        findings.append("changed input yielded a byte-identical chunk")
    output = {"passed": not findings, "issues": findings, "cases": cases,
              "different_input_detected": detected, "identity": identity(work)}
    dump(work / "controls.json", output)
    print(json.dumps({key: value for key, value in output.items() if key != "identity"}), flush=True)
    return not findings


def edge():
    return {"utc": subprocess.check_output(["date", "-u", "+%Y-%m-%dT%H:%M:%SZ"], text=True).strip(),
            "loadavg": Path("/proc/loadavg").read_text().strip(),
            "nproc": int(subprocess.check_output(["nproc"], text=True))}


def is_loaded(sample):
    return Fraction(sample["loadavg"].split()[0]) > 1


def observe(work, cell, mode):
    if os.sched_getaffinity(0) != {0}:
        raise ValueError("pin observation to CPU0")
    start = edge()
    if is_loaded(start):
        return {"status": "WAIT", "start": start}
    row = bench(work, cell, mode)
    end = edge()
    return {"status": "LOADED" if is_loaded(end) else "CLEAN", "start": start, "end": end, "data": row}


def rates(row):
    data = row["data"]
    if not data["restored_equal"] or len(data["rounds"]) != 5 or min(data["warm_ns"]) < 250000000:
        raise ValueError("timing or restoration control differs")
    if any(ns < 20000000 or n < 1 for pair in data["rounds"] for ns, n in pair):
        raise ValueError("batch below timing minimum")
    n = row["cell"][0] * MIB
    return [Fraction(n * 1000, 1) / median(Fraction(*pair[i]) for pair in data["rounds"]) for i in range(2)]


def grid():
    focus = [(*FOCAL, kib) for kib in (0, 256)]
    return focus + [cell for cell in product(SIZES, TYPES, LEVELS, CODECS, BLOCKS) if cell not in focus]


def read_receipts(work):
    path = work / "receipts.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines()]


def append(work, row):
    with (work / "receipts.jsonl").open("a") as stream:
        stream.write(json.dumps(row, separators=(",", ":")) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def collect_sizes(work):
    path = work / "size-receipts.jsonl"
    done = set()
    if path.exists():
        done = {tuple(json.loads(line)["cell"]) for line in path.read_text().splitlines()}
    for cell in grid():
        if cell in done:
            continue
        data = bench(work, cell, "verify")
        if data["rounds"] or any(data["warm_ns"]):
            raise ValueError("unexpected timer output in size-only collection")
        with path.open("a") as stream:
            stream.write(json.dumps({"cell": cell, "data": data}, separators=(",", ":")) + "\n")
        done.add(cell)
        if len(done) % 72 == 0:
            print(f"Untimed sizes {len(done)}/{len(grid())}", flush=True)


def known_answer(work):
    pinned = json.loads((work / "controls.json").read_text())
    author = json.loads((work / "author-controls.json").read_text())
    native = json.loads((work / "author-native-controls.json").read_text())
    if pinned["identity"] != identity(work) or not pinned["different_input_detected"]:
        raise ValueError("pinned controls or run identity changed")
    if author["input_sha256"] != native["input_sha256"] or author["input_sha256"] != pinned["identity"]["inputs"]["input-1MiB-u2.bin"]:
        raise ValueError("historical and current inputs differ")
    for codec, historical, observed, fixed in (("lz4", ["2.18", "2.52", "2.18"], ["2.18", "2.51", "2.18"], [481483, 480657]),
                                              ("blosclz", ["1.95"] * 3, ["1.95", "1.96", "1.96"], [537201, 536017])):
        rows = author["cases"][codec]
        native_default = native["cases"][codec]["0"]
        native_fixed = native["cases"][codec]["262144"]
        hashes = [*native_default["chunk_sha256"], native_fixed["chunk_sha256"][1]]
        if [r["ratio"] for r in rows] != historical or [r["sha256"] for r in rows] != hashes:
            raise ValueError(f"historical known answer differs for {codec}")
        row = pinned["cases"][codec]
        if (row["ratios"] != observed or not row["repeat_equal"] or
                row["default"]["actual_block"] != [262144, 131072] or
                row["fixed"]["actual_block"] != [262144, 262144] or row["fixed"]["bytes"] != fixed):
            raise ValueError(f"pinned known-answer amendment differs for {codec}")


def collect(work):
    known_answer(work)
    records = read_receipts(work)
    done = {(row["mode"], tuple(row["cell"])): row for row in records if row["status"] == "CLEAN"}
    tasks = [(mode, (*FOCAL, 0)) for mode in ("aa-v1", "aa-v2")] + [("run", cell) for cell in grid()]
    for mode, cell in tasks:
        key = mode, cell
        while key not in done:
            cmd = ["flock", LOCK, "taskset", "-c", "0", sys.executable, __file__, "observe", str(work),
                   mode, *map(str, cell)]
            data = json.loads(subprocess.check_output(cmd, text=True))
            data.update(mode=mode, cell=cell)
            append(work, data)
            if data["status"] != "CLEAN":
                time.sleep(15)
                continue
            rates(data)
            done[key] = data
        if mode.startswith("aa"):
            a, b = rates(done[key])
            spread = max(a, b) / min(a, b) - 1
            print(f"{mode} spread {float(spread):.4%}", flush=True)
            if spread > Fraction(5, 100):
                raise ValueError(f"A/A >5% in {mode}")
        else:
            count = len(done) - 2
            if count <= 2 or count % 36 == 0:
                print(f"Grid {count}/{len(grid())} CLEAN", flush=True)


def report(work, out, *, checkpoint=False):
    records = read_receipts(work)
    admitted = [row for row in records if row["mode"] == "run" and row["status"] == "CLEAN"]
    rows = {tuple(row["cell"]): row for row in admitted}
    expected = set(grid())
    missing = expected - rows.keys()
    if len(admitted) != len(rows) or rows.keys() - expected:
        raise ValueError("unexpected or duplicate grid receipts")
    if missing and not checkpoint:
        raise ValueError(f"full grid is not complete: {len(rows)}/{len(grid())}")
    if any((*FOCAL, kib) in missing for kib in (0, 256)):
        raise ValueError("both focal cells must be admitted before reporting")
    aa = [row for row in records if row["mode"].startswith("aa-") and row["status"] == "CLEAN"]
    aa_by_mode = {row["mode"]: row for row in aa}
    if len(aa) != 2 or set(aa_by_mode) != {"aa-v1", "aa-v2"}:
        raise ValueError("missing or duplicate A/A receipts")
    spreads = [max(pair) / min(pair) - 1 for pair in (rates(aa_by_mode[mode]) for mode in ("aa-v1", "aa-v2"))]
    if max(spreads) > Fraction(5, 100) or any(is_loaded(r[edge]) for r in (*admitted, *aa) for edge in ("start", "end")):
        raise ValueError("invalid A/A or load receipt")
    throughputs = {cell: rates(row) for cell, row in rows.items()}
    out.mkdir(exist_ok=True)
    with (out / "results.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("MiB", "typesize", "clevel", "codec", "requested_KiB", "library", "actual_block_bytes", "chunk_bytes", "MB_s", "ratio"))
        for cell, row in sorted(rows.items()):
            for i, size in enumerate(row["data"]["bytes"]):
                writer.writerow((*cell, ("c-blosc", "c-blosc2")[i], row["data"]["actual_block"][i], size,
                                 f"{float(throughputs[cell][i]):.9f}", f"{cell[0] * MIB / size:.9f}"))
    fixed = rows[(*FOCAL, 256)]
    default_ratio, fixed_ratio = (throughputs[(*FOCAL, kib)][1] / throughputs[(*FOCAL, kib)][0] for kib in (0, 256))
    ratio1, ratio2 = [f"{MIB / count:.2f}" for count in fixed["data"]["bytes"]]
    p1, p2 = default_ratio <= Fraction(85, 100), fixed_ratio >= 1 and ratio1 == ratio2
    excluded = sum(row["status"] == "LOADED" for row in records)
    waits = sum(row["status"] == "WAIT" for row in records)
    title = "# BLOSC-814 — timing checkpoint" if missing else "# BLOSC-814 — EPYC 4344P, one thread"
    completeness = f"Accepted {len(rows)}/{len(expected)} paired timing cells. Each restored the input exactly. "
    if missing:
        completeness += "A dash marks a cell awaiting admitted timing. "
    lines = [title, "",
             "Compression through the C compatibility APIs with byte shuffle and stock split modes. "
             "C-Blosc 1.21.6 and c-blosc2 `34faca6` used the same seed-0 buffers. The cells show "
             "**MB/s / ratio** in library order **C-Blosc → c-blosc2**. Parentheses give actual block sizes in that order "
             "in KiB, shown for defaults and when a requested block size differs. Rates are medians across five timed "
             "batches per library on pinned CPU0, with input and output buffers resident in memory.", "",
             f"A/A spreads were {float(spreads[0]):.3%} (C-Blosc) and {float(spreads[1]):.3%} (c-blosc2) against 5%. "
             f"{completeness}{excluded} timed attempts were excluded for load, "
             f"and {waits} attempts waited before timing.", "",
             "Both forecasts refer to LZ4 with the 1 MiB buffer, typesize 2 and clevel 5.", "",
             f"- P1 (65%) required a slowdown of at least 15%. c-blosc2 default / C-Blosc default measured "
             f"{float(default_ratio):.5f}× ({float(default_ratio - 1):+.2%}). {'HIT' if p1 else 'MISS'}.",
             f"- P2 (80%) required speed parity and matching ratios at 256 KiB. c-blosc2 / C-Blosc measured "
             f"{float(fixed_ratio):.5f}×. The ratios were {ratio2} and {ratio1}, with chunks of "
             f"{fixed['data']['bytes'][1]} and {fixed['data']['bytes'][0]} B. {'HIT' if p2 else 'MISS'}. "
             "Ratio equality uses two decimals and the throughput threshold uses the unrounded medians.", "",
             "[Full CSV](results.csv) · [Raw receipts](receipts.jsonl) · [Historical and pinned controls](CONTROLS.md) · "
             "[Preregistration](CALIBRATION.md)", "",
             "| MiB | typesize | clevel | Codec | Default | 32 KiB | 64 KiB | 128 KiB | 256 KiB | 512 KiB |",
             "| ---: | ---: | ---: | --- | --- | --- | --- | --- | --- | --- |"]
    for key in product(SIZES, TYPES, LEVELS, CODECS):
        cells = []
        for kib in BLOCKS:
            row = rows.get((*key, kib))
            if row is None:
                cells.append("—")
                continue
            result = " → ".join(f"{float(rate):.1f} / {key[0] * MIB / size:.2f}"
                                for rate, size in zip(rates(row), row["data"]["bytes"]))
            if kib == 0 or any(n != kib * 1024 for n in row["data"]["actual_block"]):
                blocks = [str(n // 1024) for n in row["data"]["actual_block"]]
                result += f" ({blocks[0]} → {blocks[1]})"
            cells.append(result)
        lines.append("| " + " | ".join(map(str, (*key, *cells))) + " |")
    (out / "RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def report_sizes(work, out):
    raw = [json.loads(line) for line in (work / "size-receipts.jsonl").read_text().splitlines()]
    rows = {tuple(row["cell"]): row["data"] for row in raw}
    if len(raw) != len(grid()) or set(rows) != set(grid()):
        raise ValueError(f"size grid is not complete: {len(rows)}/{len(grid())}")
    if any(not row["restored_equal"] or row["rounds"] or any(row["warm_ns"]) for row in rows.values()):
        raise ValueError("bad size receipt")
    out.mkdir(exist_ok=True)
    with (out / "sizes.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("MiB", "typesize", "clevel", "codec", "target_KiB", "library", "actual_block_bytes", "chunk_bytes", "ratio"))
        for cell, row in sorted(rows.items()):
            for i, size in enumerate(row["bytes"]):
                writer.writerow((*cell, ("c-blosc", "c-blosc2")[i], row["actual_block"][i], size,
                                 f"{cell[0] * MIB / size:.9f}"))
    lines = ["# BLOSC-814 — complete untimed size grid", "",
             "Values are complete-chunk ratios in library order C-Blosc 1.21.6 → c-blosc2 `34faca6`. The sizes in "
             "parentheses are the actual KiB blocks in that same order, shown for defaults and when a requested block "
             "is unattainable. Every cell round-tripped. This table contains no timing observations.", "",
             "[Exact chunk lengths and actual block bytes](sizes.csv) · [Raw receipts](size-receipts.jsonl)", "",
             "| MiB | typesize | clevel | Codec | Default | 32 KiB | 64 KiB | 128 KiB | 256 KiB | 512 KiB |",
             "| ---: | ---: | ---: | --- | --- | --- | --- | --- | --- | --- |"]
    for key in product(SIZES, TYPES, LEVELS, CODECS):
        cells = []
        for kib in BLOCKS:
            row = rows[(*key, kib)]
            value = " → ".join(f"{key[0] * MIB / n:.2f}" for n in row["bytes"])
            if not kib or any(n != kib * 1024 for n in row["actual_block"]):
                value += " (" + " → ".join(str(n // 1024) for n in row["actual_block"]) + ")"
            cells.append(value)
        lines.append("| " + " | ".join(map(str, (*key, *cells))) + " |")
    (out / "SIZES.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("controls", "sizes", "collect", "observe", "report", "report-checkpoint", "report-sizes"))
    parser.add_argument("work", type=Path)
    parser.add_argument("arguments", nargs="*")
    args = parser.parse_args()
    work = args.work.resolve()
    if args.phase == "controls":
        return 0 if controls(work) else 2
    if args.phase == "sizes":
        collect_sizes(work)
    elif args.phase == "collect":
        collect(work)
    elif args.phase == "observe":
        mode, mib, size, level, codec, kib = args.arguments
        print(json.dumps(observe(work, (int(mib), int(size), int(level), codec, int(kib)), mode)))
    elif args.phase in ("report", "report-checkpoint"):
        report(work, Path(args.arguments[0]), checkpoint=args.phase == "report-checkpoint")
    elif args.phase == "report-sizes":
        report_sizes(work, Path(args.arguments[0]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
