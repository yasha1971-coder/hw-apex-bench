#!/usr/bin/env python3
"""Compare checked 64 KiB readers with the frozen NBD-1 observer and offsets."""

import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "harness"))
sys.path.insert(0, str(HERE.parent / "nbd1-step0"))
import run as step0

FILES = {
    "raw": "trips.sqlite", "xz64": "trips.64KiB.sqlite.xz", "legacy12": "ace64.axn",
    **{f"ace{level}": f"ace{level}.axn" for level in (5, 6, 7, 8, 11)},
    "ace12": "ace64.axn", "zstd3": "zstd3.zst", "zstd19": "zstd19.zst",
}
ACE = ("ace5", "ace6", "ace7", "ace8", "ace11", "ace12")
PROFILES = ("legacy12", "ace5", "ace12")
TRACE_SHA = "9404093c33a92f8af40b3fb238c9e011dfe69a45b3c6eaced70f55d76b79ab70"
STEP1_ARCHIVE_SHA = "9ac94b9e81965fb5ef11e087341039ac88931a9b24897bb0c5424e47011ea450"
STEP1_PLUGIN_SHA = "c7471c6df971de6399f85b4e48c6b5a36274d5d3de68f0bb8342827a4dc2d060"
TARGET_BYTES = 228_564_864
TARGET_NS = 55_000
TITLES = {
    "raw": "Несжатый образ", "xz64": "xz 64 КиБ", "legacy12": "ACEAPEX 12, ридер шага 1",
    **{f"ace{level}": f"ACEAPEX fast {level}" for level in (5, 6, 7, 8)},
    "ace11": "ACEAPEX main 11", "ace12": "ACEAPEX main 12",
    "zstd3": "zstd-seekable 3", "zstd19": "zstd-seekable 19",
}


def plugin_args(work, export, profile=None):
    base = ["-r", "-t", "1"]
    path = str(work / FILES[export])
    if export == "raw":
        return base + ["file", path]
    if export == "xz64":
        return base + ["--filter=xz", "file", path]
    if export.startswith("zstd"):
        plugin = "zstd-seekable.so"
    elif export == "legacy12" and profile is None:
        plugin = "aceapex-region.so"
    else:
        plugin = "ace-prepared.so"
    args = base + [str(work / plugin), "file=" + path]
    if profile is not None:
        args += ["profile=" + str(profile)]
        if export == "legacy12":
            args += ["legacy=1"]
    return args


def qualify(work):
    subprocess.run(["sha256sum", "--strict", "-c", "images.sha256"], cwd=work, check=True)
    subprocess.run(["sha256sum", "--strict", "-c", "-"], cwd=work, check=True, text=True,
                   input=f"{STEP1_ARCHIVE_SHA}  ace64.axn\n{STEP1_PLUGIN_SHA}  aceapex-region.so\n")
    if sha256((work / "traces.json").read_bytes()).hexdigest() != TRACE_SHA:
        raise ValueError("the Step 0 traces differ")
    with (work / "exports.tsv").open() as stream:
        checks = list(csv.DictReader(stream, delimiter="\t"))
    if (len(checks) != len(FILES) or {row["export"] for row in checks} != FILES.keys() or
            any(row["sha256"] != step0.RAW_SHA or row["integrity_check"] != "ok" or
                row["boundary_reads"] != "ok" or not row["filesystem"].startswith("fuse")
                for row in checks)):
        raise ValueError("full-image or boundary control did not pass")
    with (work / "checksum-tests.tsv").open() as stream:
        controls = list(csv.DictReader(stream, delimiter="\t"))
    if len(controls) != 3 or any(row["EIO"] != "ok" for row in controls):
        raise ValueError("checksum rejection control did not pass")
    values = {name: (work / path).stat().st_size for name, path in FILES.items()}
    if values["xz64"] != TARGET_BYTES:
        raise ValueError("the Step 0 xz reference differs")
    (work / "sizes.json").write_text(json.dumps(values, indent=2) + "\n")


def profile_observe(work, export, round_id):
    if os.sched_getaffinity(0) != {0}:
        raise ValueError("observer must be pinned to CPU0")
    start = step0.edge()
    if step0.load_exceeds(start):
        return {"status": "WAIT", "start": start}
    started = time.monotonic_ns()
    with tempfile.TemporaryDirectory(dir=work) as directory:
        profile = Path(directory) / "phases.csv"
        step0.plugin = lambda work, export: plugin_args(work, export, profile)
        latencies = step0.random_reads(work, export, round_id)
        with profile.open() as stream:
            setup, *records = [list(map(int, row)) for row in csv.reader(stream)]
    plan = json.loads((work / "traces.json").read_text())[round_id]
    if (len(setup) != 3 or len(records) != step0.READS or
            any(len(row) != 9 or row[0] != offset or row[1] != 4096 or row[2] <= 0
                for row, (_, offset) in zip(records, plan))):
        raise ValueError("instrumented requests differ from the frozen client trace")
    row = {"start": start, "end": step0.edge(), "duration_ns": time.monotonic_ns() - started,
           "setup_ns": setup, "phases": records, "lat_ns": latencies}
    row["status"] = "CLEAN" if step0.admits(row) else "LOADED"
    return row


def aa_gate(samples):
    lanes = [step0.reduce([samples[(lane, i, "ace5")] for i in range(step0.ROUNDS)])
             for lane in ("aa-a", "aa-b")]
    spreads = [max(a, b) / min(a, b) - 1 for a, b in zip(*lanes)]
    if any(value > limit for value, limit in zip(spreads, (0.05, 0.10, 0.05))):
        raise ValueError(f"A/A exceeded p50/p99/sequential thresholds: {spreads}")
    return spreads


def verified_profiles(path):
    clean = {}
    for row in step0.ledger(path):
        if row["status"] != "CLEAN":
            continue
        key = row["round"], row["export"]
        if (key in clean or not step0.admits(row) or
                any(row[b]["nproc"] != 1 for b in ("start", "end")) or
                len(row["lat_ns"]) != step0.READS or len(row["phases"]) != step0.READS):
            raise ValueError(f"invalid CLEAN profile receipt for {key}")
        clean[key] = row
    return clean


def observe_until_clean(work, path, lane, round_id, export, previous_long=False):
    action = "profile-observe" if lane == "profile" else "observe"
    while True:
        command = ["flock", step0.LOCK, "taskset", "-c", "0", sys.executable, __file__,
                   action, str(work), export, str(round_id)]
        if action == "observe" and previous_long:
            command.append("long")
        observed = subprocess.run(command, capture_output=True, text=True)
        if observed.returncode:
            raise ValueError(observed.stderr or observed.stdout)
        row = json.loads(observed.stdout)
        row.update(lane=lane, round=round_id, export=export)
        step0.append(path, row)
        print(lane, round_id + 1, export, row["status"], flush=True)
        if row["status"] == "FAILED":
            raise ValueError(row["error"])
        if row["status"] == "CLEAN":
            return
        previous_long |= step0.is_long(row)
        time.sleep(20)


def collect(work):
    qualify(work)
    path = work / "receipts.jsonl"
    samples = step0.verified(path)
    long_exports = {row["export"] for row in step0.ledger(path) if step0.is_long(row)}

    def sample(lane, round_id, export):
        if (lane, round_id, export) not in samples:
            observe_until_clean(work, path, lane, round_id, export, export in long_exports)

    for i in range(step0.ROUNDS):
        for lane in (("aa-a", "aa-b") if i % 2 == 0 else ("aa-b", "aa-a")):
            sample(lane, i, "ace5")
    print("A/A PASS", aa_gate(step0.verified(path)), flush=True)

    exports = list(FILES)
    profile_path = work / "profile.jsonl"
    profiles = verified_profiles(profile_path)
    for i in range(step0.ROUNDS):
        for export in exports[i:] + exports[:i]:
            sample("grid", i, export)
        for export in (PROFILES if i % 2 == 0 else PROFILES[::-1]):
            if (i, export) not in profiles:
                observe_until_clean(work, profile_path, "profile", i, export)
    subprocess.run(["sha256sum", "--strict", "-c", "images.sha256"], cwd=work, check=True)
    print("NBD-1 step 2 complete", flush=True)


def summarize_profile(rows):
    fields = ("server", "lookup", "allocate", "decode", "verify", "copy", "allocations")
    result = {key: median(median(p[i + 2] for p in row["phases"]) for row in rows)
              for i, key in enumerate(fields)}
    for i, key in enumerate(("open", "table", "scratch")):
        result[key] = median(row["setup_ns"][i] for row in rows)
    result["client"] = median(median(row["lat_ns"]) for row in rows)
    result["transport"] = median(
        median(client - sample[2] for client, sample in zip(row["lat_ns"], row["phases"]))
        for row in rows)
    result["unclassified"] = median(
        median(sample[2] - sum(sample[3:8]) for sample in row["phases"]) for row in rows)
    return result


def report(work, out):
    samples = step0.verified(work / "receipts.jsonl")
    profiles = verified_profiles(work / "profile.jsonl")
    spreads = aa_gate(samples)
    sizes = json.loads((work / "sizes.json").read_text())
    stats = {export: step0.reduce([samples[("grid", i, export)] for i in range(step0.ROUNDS)])
             for export in FILES}
    phase = {export: summarize_profile([profiles[(i, export)] for i in range(step0.ROUNDS)])
             for export in PROFILES}
    results = {"sizes": sizes, "stats_ns": stats, "phase_ns": phase, "aa_spreads": spreads}
    (out / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    us = lambda ns: f"{ns / 1000:.2f}"
    lines = [
        "# NBD-1, шаг 2", "",
        "ace-core, EPYC 4344P, CPU0, один поток nbdkit, файлы в кэше ОС. "
        "Тот же SQLite 1 126 711 296 Б и те же пять трасс по 1000 чтений 4 КиБ. "
        "Ниже медианы пяти p50 и пяти p99 без фазовых таймеров.", "",
        "| Экспорт | Размер, Б | p50, мкс | p99, мкс |",
        "| --- | ---: | ---: | ---: |",
    ]
    for export in FILES:
        p50, p99, _ = stats[export]
        size = f"{sizes[export]:,}".replace(",", " ")
        lines.append(f"| {TITLES[export]} | {size} | {us(p50)} | {us(p99)} |")
    lines += ["", "## Фазы запроса", "",
              "Отдельные наблюдения с таймерами. Серверный интервал — вызов плагина. "
              "В строке NBD/nbdkit и клиент приведена медиана попарной разности "
              "клиентского и серверного интервалов. Строки с медианами могут не складываться.", "",
              "| Фаза | Старый main 12 | fast 5 | Подготовленный main 12 |",
              "| --- | ---: | ---: | ---: |"]
    for label, key in (
            ("Клиент целиком, мкс", "client"), ("NBD/nbdkit и клиент, мкс", "transport"),
            ("Внутри плагина, мкс", "server"), ("Поиск блока и горячий разбор таблиц, мкс", "lookup"),
            ("Выделение и освобождение, мкс", "allocate"), ("Декодирование блока, мкс", "decode"),
            ("Проверка XXH3, мкс", "verify"), ("Копирование 4 КиБ, мкс", "copy"),
            ("Прочий код и таймеры, мкс", "unclassified"), ("Выделений на запрос", "allocations"),
            ("Однократно открыть и mmap, мкс", "open"), ("Однократно подготовить таблицы, мкс", "table"),
            ("Однократно выделить рабочие буферы, мкс", "scratch")):
        values = [("—" if e == "legacy12" and key in ("scratch", "verify") else
                   str(phase[e][key]) if key == "allocations" else us(phase[e][key])) for e in PROFILES]
        lines.append(f"| {label} | {' | '.join(values)} |")
    improve = 1 - stats["ace12"][0] / stats["legacy12"][0]
    p1_decode = phase["ace5"]["decode"]
    p1 = 5000 <= p1_decode <= 10000 and p1_decode < phase["ace5"]["client"] / 2
    p2 = any(stats[e][0] <= TARGET_NS for e in ACE[:4]) and improve >= 0.15
    p3 = all(sizes[e] > TARGET_BYTES for e in ACE)
    wins = [TITLES[e] for e in (*ACE, "zstd3", "zstd19")
            if sizes[e] <= TARGET_BYTES and stats[e][0] <= TARGET_NS]
    events = Counter(row["status"] for f in ("receipts.jsonl", "profile.jsonl") for row in step0.ledger(work / f))
    lines += ["", "## Арбитр", "",
              "Пороги — p50 ≤55 мкс и размер ≤228 564 864 Б. Сравнение до округления.",
              f"p50 уровня 12 с тем же архивом сократился на {improve:.2%}. "
              f"Прогнозы P1 / P2 / P3 — {' / '.join('HIT' if p else 'MISS' for p in (p1, p2, p3))}.",
              "Оба порога прошли " + ", ".join(wins) + "." if wins else "Ни один сжатый вариант не прошёл оба порога.",
              f"A/A p50 / p99 / последовательного чтения — {' / '.join(f'{x:.2%}' for x in spreads)}. "
              f"Исключено LOADED {events['LOADED']}, ожиданий WAIT {events['WAIT']}. "
              "Все экспорты прошли граничные чтения, полный SHA-256 и PRAGMA integrity_check. "
              "Fast, основной профиль и zstd-seekable отвергли контроль с несовпадающей контрольной суммой.", "",
              "[Прогноз](CALIBRATION.md) · [Числа до округления](results.json) · "
              "[Замеры](receipts.jsonl.gz) · [Фазы](profile.jsonl.gz) · [Контроль NBD](exports.tsv) · "
              "[Хэши образов](images.sha256) · [Сборка](build-info.txt) · [Хост](host.txt) · "
              "[Манифест отчёта](EVIDENCE.sha256)", ""]
    (out / "RESULTS.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("qualify", "collect", "observe", "profile-observe", "report"))
    parser.add_argument("work", type=Path)
    parser.add_argument("args", nargs="*")
    args = parser.parse_args()
    work = args.work.resolve()
    step0.FILES = FILES
    step0.plugin = plugin_args
    if args.phase == "observe":
        export, r, *hint = args.args
        print(json.dumps(step0.observe(work, export, int(r), hint == ["long"])))
    elif args.phase == "profile-observe":
        export, r = args.args
        print(json.dumps(profile_observe(work, export, int(r))))
    elif args.phase == "qualify":
        qualify(work)
    elif args.phase == "collect":
        collect(work)
    else:
        report(work, Path(args.args[0]))
