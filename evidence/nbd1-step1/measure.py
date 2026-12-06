#!/usr/bin/env python3
"""Use the Step 0 observer with the two ACEAPEX NBD exports."""

import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "harness"))
sys.path.insert(0, str(HERE.parent / "nbd1-step0"))
import run as step0

FILES = {"raw": "trips.sqlite", "ace64": "ace64.axn", "ace1m": "ace1m.axn"}
EXPORTS = ("ace64", "ace1m")
TRACE_SHA = "9404093c33a92f8af40b3fb238c9e011dfe69a45b3c6eaced70f55d76b79ab70"
TARGET_BYTES = 228_564_864
TARGET_NS = 55_000


def plugin_args(work, export):
    return ["-r", "-t", "1", str(work / "aceapex-region.so"), "file=" + str(work / FILES[export])]


def collect_checks(work):
    subprocess.run(["sha256sum", "--strict", "-c", "images.sha256"], cwd=work, check=True)
    if sha256((work / "traces.json").read_bytes()).hexdigest() != TRACE_SHA:
        raise ValueError("the Step 0 traces differ")
    with (work / "exports.tsv").open() as stream:
        controls = list(csv.DictReader(stream, delimiter="\t"))
    if (len(controls) != 2 or {row["export"] for row in controls} != set(EXPORTS) or
            any(row["sha256"] != step0.RAW_SHA or row["integrity_check"] != "ok" or
                row["boundary_reads"] != "ok" for row in controls)):
        raise ValueError("full-image or boundary control did not pass")
    sizes = {name: (work / FILES[name]).stat().st_size for name in EXPORTS}
    (work / "sizes.json").write_text(json.dumps(sizes, indent=2) + "\n")


def aa_gate(samples):
    lanes = [step0.reduce([samples[(lane, i, "ace64")] for i in range(step0.ROUNDS)])
             for lane in ("aa-a", "aa-b")]
    spreads = [max(a, b) / min(a, b) - 1 for a, b in zip(*lanes)]
    if any(value > limit for value, limit in zip(spreads, (0.05, 0.10, 0.05))):
        raise ValueError(f"A/A exceeded p50/p99/seq thresholds: {spreads}")
    return spreads


def collect(work):
    collect_checks(work)
    path = work / "receipts.jsonl"
    samples = step0.verified(path)
    long_exports = {row["export"] for row in step0.ledger(path) if step0.is_long(row)}

    def sample(lane, round_id, export):
        key = lane, round_id, export
        while key not in samples:
            command = ["flock", step0.LOCK, "taskset", "-c", "0", sys.executable, __file__,
                       "observe", str(work), export, str(round_id)]
            if export in long_exports:
                command.append("long")
            observed = subprocess.run(command, capture_output=True, text=True, check=True)
            row = json.loads(observed.stdout)
            row.update(lane=lane, round=round_id, export=export)
            step0.append(path, row)
            if row["status"] == "FAILED":
                raise ValueError(row["error"])
            if step0.is_long(row):
                long_exports.add(export)
            print(lane, round_id + 1, export, row["status"], flush=True)
            if row["status"] == "CLEAN":
                samples[key] = row
            else:
                time.sleep(20)

    for i in range(step0.ROUNDS):
        for lane in (("aa-a", "aa-b") if i % 2 == 0 else ("aa-b", "aa-a")):
            sample(lane, i, "ace64")
    print("A/A PASS", aa_gate(samples), flush=True)
    for i in range(step0.ROUNDS):
        for export in (EXPORTS if i % 2 == 0 else EXPORTS[::-1]):
            sample("grid", i, export)
    subprocess.run(["sha256sum", "--strict", "-c", "images.sha256"], cwd=work, check=True)
    print("NBD-1 step 1 complete", flush=True)


def report(work, out):
    path = work / "receipts.jsonl"
    samples = step0.verified(path)
    spreads = aa_gate(samples)
    sizes = json.loads((work / "sizes.json").read_text())
    stats = {export: step0.reduce([samples[("grid", i, export)] for i in range(step0.ROUNDS)])
             for export in EXPORTS}
    events = Counter(row["status"] for row in step0.ledger(path))
    lines = ["# NBD-1, шаг 1", "",
             "SQLite 1 126 711 296 Б, ace-core EPYC 4344P, CPU0. Пять раундов по 1000 холодных чтений 4 КиБ. "
             "Трасса, клиент, Unix-сокет и состояние файлов в кэше ОС соответствуют шагу 0.", "",
             "| Экспорт | Размер, Б | p50, мкс | p99, мкс | Последовательно, МБ/с | p50 ≤55 мкс | Размер ≤228 564 864 Б |",
             "| --- | ---: | ---: | ---: | ---: | :---: | :---: |"]
    winners = []
    for export, title in (("ace64", "ACEAPEX 64 КиБ"), ("ace1m", "ACEAPEX 1 МиБ")):
        p50, p99, seq = stats[export]
        latency_ok, size_ok = p50 <= TARGET_NS, sizes[export] <= TARGET_BYTES
        lines.append(f"| {title} | {sizes[export]} | {p50/1000:.2f} | {p99/1000:.2f} | "
                     f"{step0.RAW_BYTES*1000/seq:.2f} | {'да' if latency_ok else 'нет'} | {'да' if size_ok else 'нет'} |")
        if latency_ok and size_ok:
            winners.append(title)
    lines.extend(["| XZ 64 КиБ, шаг 0 | 228564864 | 533.74 | 627.94 | 127.69 | нет | да |", "",
                  f"**Оба порога прошли** — {', '.join(winners)}." if winners else "**Совместная цель не достигнута.**",
                  "", f"P1 {'HIT' if stats['ace64'][0] <= TARGET_NS else 'MISS'}. "
                  f"P2 {'HIT' if sizes['ace64'] <= TARGET_BYTES else 'MISS'}. "
                  f"P3 {'HIT' if stats['ace1m'][0] > TARGET_NS else 'MISS'} "
                  f"(гипотеза о меньшем архиве {'HIT' if sizes['ace1m'] < sizes['ace64'] else 'MISS'}).",
                  "", f"A/A p50 / p99 / последовательного чтения — "
                  f"{spreads[0]:.2%} / {spreads[1]:.2%} / {spreads[2]:.2%}. "
                  f"Исключено по нагрузке {events['LOADED']}, ожиданий {events['WAIT']}. "
                  "Оба живых экспорта прошли граничные чтения, полный SHA-256 и PRAGMA integrity_check.", "",
                  "[Прогноз](CALIBRATION.md) · [Сырые квитанции](receipts.jsonl) · "
                  "[Контроль NBD](exports.tsv) · [Хэши](images.sha256)"])
    out.mkdir(parents=True, exist_ok=True)
    (out / "RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("collect", "observe", "report"))
    parser.add_argument("work", type=Path)
    parser.add_argument("args", nargs="*")
    args = parser.parse_args()
    directory = args.work.resolve()
    if args.phase == "observe":
        export, r, *hint = args.args
        step0.FILES = FILES
        step0.plugin = plugin_args
        print(json.dumps(step0.observe(directory, export, int(r), hint == ["long"])))
    elif args.phase == "collect":
        collect(directory)
    else:
        report(directory, Path(args.args[0]))
