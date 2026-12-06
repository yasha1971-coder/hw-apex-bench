#!/usr/bin/env python3
"""NBD-1 measurement orchestration using the retained HWAB-NBD probe and stock tools."""

import argparse
from collections import Counter
import csv
import json
import os
from pathlib import Path
import random
from statistics import median
import subprocess
import sys
import tempfile
import time

from admission import admits, edge, is_long, load_exceeds, long_start_ok
from nbd_xz_probe import GRANULE, Server, data_granules, pct, plan_a_c, run_series

FILES = {"raw": "trips.sqlite", "xz1m": "trips.1MiB.sqlite.xz", "xz64": "trips.64KiB.sqlite.xz"}
RAW_BYTES = 1_126_711_296
RAW_SHA = "1cab652605d1b9538c54b1a2bac05965d7cbc18570ad2c7034adbbc1c7aa8e7c"
READS = 1000
ROUNDS = 5
LOCK = "/run/lock/ovh-bench.lock"


def ledger(path):
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def append(path, row):
    with path.open("a") as stream:
        stream.write(json.dumps(row, separators=(",", ":")) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def plugin(work, export):
    return ["-r", *(["--filter=xz"] if export != "raw" else []), "file", str(work / FILES[export])]


def random_reads(work, export, round_id):
    import nbd

    plan = json.loads((work / "traces.json").read_text())[round_id]
    with tempfile.TemporaryDirectory(dir=work) as directory:
        server = Server("/usr/bin/nbdkit", plugin(work, export), directory)
        handle = nbd.NBD()
        fd = os.open(work / FILES["raw"], os.O_RDONLY)
        try:
            handle.connect_unix(server.sock)
            if handle.get_size() != RAW_BYTES:
                raise ValueError(f"{export}: incorrect export size")
            timings, bad = run_series(handle, fd, plan)
            handle.shutdown()
        finally:
            os.close(fd)
            server.stop()
    if bad or len(timings["A"]) != READS:
        raise ValueError(f"{export}: {bad} comparison failures")
    return timings["A"]


def sequential(work, export):
    with tempfile.TemporaryDirectory(dir=work) as directory:
        server = Server("/usr/bin/nbdkit", plugin(work, export), directory)
        try:
            uri = "nbd+unix:///?socket=" + server.sock
            cmd = [str(work / "tools/usr/bin/nbdcopy"), "--no-extents", "--synchronous",
                   "--connections=1", "--threads=1", "--requests=1", "--request-size=1048576", uri, "null:"]
            started = time.monotonic_ns()
            subprocess.run(cmd, check=True, timeout=600, stdout=subprocess.DEVNULL)
            return time.monotonic_ns() - started
        finally:
            server.stop()


def observe(work, export, round_id, long_expected=False):
    if os.sched_getaffinity(0) != {0}:
        raise ValueError("observer must be pinned to CPU0")
    start = edge()
    if load_exceeds(start) or (long_expected and not long_start_ok(start)):
        return {"status": "WAIT", "start": start}
    started = time.monotonic_ns()
    try:
        values = random_reads(work, export, round_id)
        seq = sequential(work, export)
    except (ValueError, RuntimeError, subprocess.SubprocessError) as error:
        return {"status": "FAILED", "start": start, "end": edge(), "error": str(error)}
    row = {"start": start, "duration_ns": time.monotonic_ns() - started, "end": edge(),
           "lat_ns": values, "seq_ns": seq, "bytes_compared": READS * 4096}
    row["status"] = "CLEAN" if admits(row) else "LOADED"
    return row


def verified(path):
    rows = {}
    for row in ledger(path):
        if row["status"] != "CLEAN":
            continue
        key = row["lane"], row["round"], row["export"]
        if (key in rows or not admits(row) or any(row[b]["nproc"] != 1 for b in ("start", "end")) or
                len(row["lat_ns"]) != READS or row["bytes_compared"] != READS * 4096 or row["seq_ns"] <= 0):
            raise ValueError(f"invalid CLEAN receipt for {key}")
        rows[key] = row
    return rows


def reduce(rows):
    if len(rows) != ROUNDS:
        raise ValueError("expected five observations")
    return (median(pct(row["lat_ns"], 0.50) for row in rows),
            median(pct(row["lat_ns"], 0.99) for row in rows), median(row["seq_ns"] for row in rows))


def aa_gate(samples):
    lanes = [reduce([samples[(lane, i, "xz64")] for i in range(ROUNDS)]) for lane in ("aa-a", "aa-b")]
    spreads = [max(a, b) / min(a, b) - 1 for a, b in zip(*lanes)]
    if any(value > limit for value, limit in zip(spreads, (0.05, 0.10, 0.05))):
        raise ValueError(f"A/A exceeded p50/p99/seq thresholds: {spreads}")
    return spreads


def prepare(work):
    if (work / FILES["raw"]).stat().st_size != RAW_BYTES:
        raise ValueError("raw image length changed")
    subprocess.run(["sha256sum", "--strict", "-c", "images.sha256"], cwd=work, check=True)
    with (work / "exports.tsv").open() as stream:
        checks = list(csv.DictReader(stream, delimiter="\t"))
    if ({row["export"] for row in checks} != FILES.keys() or len(checks) != 3 or
            any(row["integrity_check"] != "ok" or row["sha256"] != RAW_SHA or
                not row["filesystem"].startswith("fuse") for row in checks)):
        raise ValueError("missing or failed live NBD SQLite integrity control")
    granules = data_granules(work / FILES["raw"], RAW_BYTES)
    traces = [[(kind, offset) for kind, offset in plan_a_c(random.Random(20261206 * 1000 + i * 100),
                                                          granules, GRANULE, READS, RAW_BYTES) if kind == "A"]
              for i in range(ROUNDS)]
    (work / "traces.json").write_text(json.dumps(traces, separators=(",", ":")) + "\n")
    sizes = {key: (work / filename).stat().st_size for key, filename in FILES.items()}
    (work / "sizes.json").write_text(json.dumps(sizes, indent=2) + "\n")


def collect(work):
    prepare(work)
    path = work / "receipts.jsonl"
    samples = verified(path)
    long_exports = {row["export"] for row in ledger(path) if is_long(row)}

    def sample(lane, round_id, export):
        key = lane, round_id, export
        while key not in samples:
            cmd = ["flock", LOCK, "taskset", "-c", "0", sys.executable, __file__,
                   "observe", str(work), export, str(round_id)]
            if export in long_exports:
                cmd.append("long")
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            row = json.loads(result.stdout)
            row.update(lane=lane, round=round_id, export=export)
            append(path, row)
            if row["status"] == "FAILED":
                raise ValueError(row["error"])
            if is_long(row):
                long_exports.add(export)
            print(lane, round_id + 1, export, row["status"], flush=True)
            if row["status"] == "CLEAN":
                samples[key] = row
            else:
                time.sleep(20)

    for i in range(ROUNDS):
        for lane in (("aa-a", "aa-b") if i % 2 == 0 else ("aa-b", "aa-a")):
            sample(lane, i, "xz64")
    print("A/A PASS", aa_gate(samples), flush=True)
    exports = list(FILES)
    for i in range(ROUNDS):
        shift = i % len(exports)
        for export in exports[shift:] + exports[:shift]:
            sample("grid", i, export)
    subprocess.run(["sha256sum", "--strict", "-c", "images.sha256"], cwd=work, check=True)
    print("NBD-1 complete", flush=True)


def report(work, out):
    path = work / "receipts.jsonl"
    samples = verified(path)
    spreads = aa_gate(samples)
    stats = {export: reduce([samples[("grid", i, export)] for i in range(ROUNDS)]) for export in FILES}
    sizes = json.loads((work / "sizes.json").read_text())
    counts = Counter(row["status"] for row in ledger(path))
    fastest = min(("xz1m", "xz64"), key=lambda export: (stats[export][0], stats[export][1]))
    cold50, cold99 = (stats[fastest][i] / stats["raw"][i] for i in (0, 1))
    room = stats[fastest][0] > 100_000 and min(cold50, cold99) >= 10
    p1 = min(stats["xz64"][i] / stats["raw"][i] for i in (0, 1)) >= 10
    p2 = stats["xz1m"][0] / stats["xz64"][0] >= 5
    lines = ["# NBD-1, шаг 0", "",
             "SQLite 1 126 711 296 Б, ace-core EPYC 4344P, CPU0. Пять раундов, по 1000 холодных чтений 4 КиБ. "
             "Один NBD-клиент, Unix-сокет, файлы в кэше ОС, новый сервер для каждой серии. "
             "Каждый ответ случайного чтения совпал с исходным образом.", "",
             "| Экспорт | Размер, Б | p50, мкс | p99, мкс | Последовательно, МБ/с |",
             "| --- | ---: | ---: | ---: | ---: |"]
    for export, label in (("raw", "nbdkit file"), ("xz1m", "XZ, 1 МиБ"), ("xz64", "XZ, 64 КиБ")):
        p50, p99, seq = stats[export]
        lines.append(f"| {label} | {sizes[export]} | {p50/1000:.2f} | {p99/1000:.2f} | {RAW_BYTES*1000/seq:.2f} |")
    lines.extend(["", f"**Запас ×10 {'есть' if room else 'не подтверждён'}**. Для быстрейшего XZ отношение к raw NBD "
                  f"составило {cold50:.2f}× по p50 и {cold99:.2f}× по p99.", "",
                  f"P1 {'HIT' if p1 else 'MISS'}. P2 {'HIT' if p2 else 'MISS'} "
                  f"(снижение p50 между блоками {stats['xz1m'][0]/stats['xz64'][0]:.2f}×). "
                  f"A/A p50 / p99 / последовательного чтения — "
                  f"{spreads[0]:.2%} / {spreads[1]:.2%} / {spreads[2]:.2%}. "
                  f"Исключено по нагрузке {counts['LOADED']}.", "",
                  "На всех трёх живых NBD-экспортах SQLite вернула `integrity_check=ok`, "
                  "SHA-256 восстановленного образа совпал с исходным.", "",
                  "Из HWAB-NBD взяты nbdkit file/xz, libnbd-клиент, холодные смещения, сверка ответов и квантили. "
                  "Измерена новая база NYC TLC. [HWAB-NBD-1c](../hwab-nbd-1-20261121/README.md)", "",
                  "[Протокол и прогноз](CALIBRATION.md) · [Сырые квитанции](receipts.jsonl) · "
                  "[Контроль NBD](exports.tsv) · [Хэши образов](images.sha256)"])
    out.mkdir(parents=True, exist_ok=True)
    (out / "RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("collect", "observe", "report"))
    parser.add_argument("work", type=Path)
    parser.add_argument("args", nargs="*")
    a = parser.parse_args()
    root = a.work.resolve()
    if a.phase == "observe":
        export, r, *hint = a.args
        print(json.dumps(observe(root, export, int(r), hint == ["long"])))
    elif a.phase == "collect":
        collect(root)
    else:
        report(root, Path(a.args[0]))
