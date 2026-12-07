#!/usr/bin/env python3
"""NBD-1 step 3 qualification, measurements and report."""

import argparse
from collections import Counter
import csv
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import time

from nbd_io import PAGE, VARIANTS, fingerprint, step0, step2
from workload import COUNTS, DEPTHS, QUEUE_READS, offsets_for, read_queue, read_sql

LABELS = {
    "raw": "raw", "ace7": "ACEAPEX fast 7", "ace8": "ACEAPEX fast 8",
    "zstd3": "zstd-seekable 3", "zstd19": "zstd-seekable 19", "xz64": "xz 64 КиБ",
}
QUEUE_PARTS = {f"qd{depth}": depth for depth in DEPTHS}


def part_order(round_id):
    queue = tuple(QUEUE_PARTS)
    return (*COUNTS, *(queue[::-1] if round_id % 2 else queue))


def controls(work):
    with (work / "controls.tsv").open() as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    if len(rows) != len(VARIANTS) or {r["export"] for r in rows} != set(VARIANTS):
        raise ValueError("the six NBD controls are required")
    for row in rows:
        name = step2.FILES[row["export"]]
        if (row["export_sha256"] != step0.RAW_SHA or row["boundary_reads"] != "ok" or
                row["integrity_check"] != "ok" or int(row["size_bytes"]) != (work / name).stat().st_size):
            raise ValueError(f"{name}: control failed")
    return {row["export"]: row for row in rows}


def observe(work, variant, round_id, long_expected, part=None):
    if os.sched_getaffinity(0) != {0}:
        raise ValueError("observer must be pinned to CPU0")
    plans = json.loads((work / "plans.json").read_text())[round_id]
    reference = json.loads((work / "expected.json").read_text())[round_id]
    offsets = offsets_for(work, round_id)
    start = step0.edge()
    if step0.load_exceeds(start) or (long_expected and not step0.long_start_ok(start)):
        return {"status": "WAIT", "start": start}
    if part == "aggregate" and float(start["loadavg"].split()[0]) > 0.30:
        return {"status": "WAIT", "start": start, "reason": "leave load headroom for the xz aggregation"}
    started = time.monotonic_ns()
    try:
        kinds = (part,) if part in COUNTS else () if part else COUNTS
        sql = {kind: read_sql(work, variant, kind, plans[kind], reference[kind]) for kind in kinds}
        depths = [QUEUE_PARTS[name] for name in part_order(round_id) if name in QUEUE_PARTS and
                  (part is None or name == part)]
        queue = {str(depth): read_queue(work, variant, offsets, depth) for depth in depths}
    except Exception as error:
        return {"status": "FAILED", "start": start, "end": step0.edge(),
                "error": f"{type(error).__name__}: {error}"}
    row = {"start": start, "end": step0.edge(), "duration_ns": time.monotonic_ns() - started,
           "sql_ns": sql, "queue_ns": queue}
    row["status"] = "CLEAN" if step0.admits(row) else "LOADED"
    return row


def verified(path):
    samples = {}
    for row in step0.ledger(path):
        if row["status"] != "CLEAN":
            continue
        key = row["lane"], row["round"], row["export"]
        part = row.get("part")
        query_types = set(COUNTS)
        queue_types = set(map(str, DEPTHS))
        if part is not None:
            if row["lane"] != "grid" or row["export"] != "xz64" or part not in part_order(row["round"]):
                raise ValueError(f"invalid xz sub-run for {key}")
            key += (part,)
            query_types = {part} if part in COUNTS else set()
            queue_types = {str(QUEUE_PARTS[part])} if part in QUEUE_PARTS else set()
        if (key in samples or not step0.admits(row) or
                any(row[b]["nproc"] != 1 for b in ("start", "end")) or
                row["sql_ns"].keys() != query_types or row["queue_ns"].keys() != queue_types or
                any(len(row["sql_ns"][k]) != COUNTS[k] or min(row["sql_ns"][k]) <= 0 for k in query_types) or
                any(row["queue_ns"][d] <= 0 for d in queue_types)):
            raise ValueError(f"invalid CLEAN receipt for {key}")
        samples[key] = row
    return samples


def merge_xz(samples, parts):
    for i in range(step0.ROUNDS):
        key = ("grid", i, "xz64")
        keys = [(*key, part) for part in part_order(i)]
        if key in samples or any(k not in parts for k in keys):
            continue
        group = [parts[k] for k in keys]
        samples[key] = {field: {k: v for row in group for k, v in row[field].items()}
                        for field in ("sql_ns", "queue_ns")}


def reduce(rows):
    if len(rows) != step0.ROUNDS:
        raise ValueError("expected five rounds")
    result = {}
    for kind in COUNTS:
        vectors = [row["sql_ns"][kind] for row in rows]
        flat = sorted(value for vector in vectors for value in vector)
        p99 = flat[(99 * len(flat) + 99) // 100 - 1]
        result[kind] = {"p50_ns": median(flat), "p99_ns": p99, "sum_ns": sum(flat),
                        "batch_ns": median(sum(v) for v in vectors), "n": len(flat)}
    result["mb_s"] = {str(d): median(QUEUE_READS * PAGE * 1000 / row["queue_ns"][str(d)] for row in rows)
                      for d in DEPTHS}
    return result


def aa_gate(samples):
    pair = [reduce([samples[(lane, i, "ace7")] for i in range(step0.ROUNDS)])
            for lane in ("aa-a", "aa-b")]
    comparisons = [(kind, field, limit) for kind in COUNTS
                   for field, limit in (("p50_ns", 0.05), ("p99_ns", 0.10), ("batch_ns", 0.05))]
    comparisons.extend(("mb_s", str(depth), 0.05) for depth in DEPTHS)
    spreads = {}
    for group, field, limit in comparisons:
        lo, hi = sorted((pair[0][group][field], pair[1][group][field]))
        spreads[f"{group}.{field}"] = {"fraction": hi / lo - 1, "limit": limit}
    return spreads


def collect(work):
    controls(work)
    if fingerprint(work / "traces.json") != step2.TRACE_SHA:
        raise ValueError("the Step 2 queue trace differs")
    path = work / "receipts.jsonl"
    samples = verified(path)
    part_path = work / "xz-receipts.jsonl"
    parts = verified(part_path)
    long_cases = {r["export"] for r in step0.ledger(path) if step0.is_long(r)}

    def sample(lane, round_id, variant, part=None, defer=False):
        key = lane, round_id, variant
        sink, seen = (path, samples) if part is None else (part_path, parts)
        if part:
            key += (part,)
        while key not in seen:
            cmd = ["flock", step0.LOCK, "taskset", "-c", "0", sys.executable, __file__,
                   "observe", str(work), variant, str(round_id)]
            if part:
                cmd.append(part)
            if variant in long_cases:
                cmd.append("long")
            done = subprocess.run(cmd, capture_output=True, text=True, check=True)
            row = json.loads(done.stdout)
            row.update(lane=lane, round=round_id, export=variant)
            if part:
                row["part"] = part
            step0.append(sink, row)
            print(lane, round_id + 1, variant, part or "all", row["status"], flush=True)
            if row["status"] == "FAILED":
                raise ValueError(row["error"])
            if step0.is_long(row):
                long_cases.add(variant)
            if row["status"] == "CLEAN":
                seen[key] = row
            elif defer:
                return
            else:
                time.sleep(20)

    for i in range(step0.ROUNDS):
        for lane in (("aa-a", "aa-b") if i % 2 == 0 else ("aa-b", "aa-a")):
            sample(lane, i, "ace7")
    spreads = aa_gate(samples)
    (work / "aa.json").write_text(json.dumps(spreads, indent=2) + "\n")
    failed = {k: v for k, v in spreads.items() if v["fraction"] > v["limit"]}
    if failed:
        raise ValueError(f"A/A exceeded the registered limits: {failed}")
    print("A/A PASS", flush=True)
    for i in range(step0.ROUNDS):
        order = VARIANTS[i:] + VARIANTS[:i]
        for name in (order[::-1] if i % 2 else order):
            if name == "xz64":
                if ("grid", i, name) not in samples:
                    for part in part_order(i):
                        sample("grid", i, name, part, defer=part == "aggregate")
            else:
                sample("grid", i, name)
    for i in range(step0.ROUNDS):
        if ("grid", i, "xz64") not in samples:
            sample("grid", i, "xz64", "aggregate")
    print("NBD-1 step 3 complete", flush=True)


def tag(value):
    return "HIT" if value else "MISS"


def write_report(work):
    controls(work)
    path = work / "receipts.jsonl"
    samples = verified(path)
    part_path = work / "xz-receipts.jsonl"
    merge_xz(samples, verified(part_path))
    spreads = aa_gate(samples)
    if any(v["fraction"] > v["limit"] for v in spreads.values()):
        raise ValueError("A/A did not pass")
    results = {name: reduce([samples[("grid", i, name)] for i in range(step0.ROUNDS)])
               for name in VARIANTS}
    ratios = {}
    for kind in COUNTS:
        t = {name: result[kind]["p50_ns"] for name, result in results.items()}
        ratios[kind] = {level: {"fast/raw": t[level] / t["raw"],
                               "zstd3/fast": t["zstd3"] / t[level],
                               "zstd19/fast": t["zstd19"] / t[level]}
                        for level in ("ace7", "ace8")}
    point = ratios["point"]
    p1 = all(1.05 <= r["fast/raw"] <= 1.50 and 1.15 <= r["zstd3/fast"] <= 1.90 and
             1.15 <= r["zstd19/fast"] <= 1.90 for r in point.values())
    p2 = all(ratios[kind][level]["zstd3/fast"] < point[level]["zstd3/fast"]
             for kind in ("range", "aggregate") for level in point)
    p3 = all(1 <= results[level]["mb_s"]["16"] / results[level]["mb_s"]["4"] <= 1.25 and
             all(results[level]["mb_s"][str(depth)] > results[zstd]["mb_s"][str(depth)]
                 for depth in DEPTHS for zstd in ("zstd3", "zstd19")) for level in point)
    events = Counter(r["status"] for ledger in (path, part_path) for r in step0.ledger(ledger))
    payload = {"results": results, "ratio_p50": ratios, "aa": spreads, "events": events,
               "predictions": {"P1": tag(p1), "P2": tag(p2), "P3": tag(p3)}}
    (work / "results.json").write_text(json.dumps(payload, indent=2) + "\n")

    def fmt(stats):
        return f"{stats['p50_ns']/1e6:.3f} / {stats['p99_ns']/1e6:.3f} · {stats['sum_ns']/1e9:.3f}"

    lines = [
        "# NBD-1, шаг 3", "",
        "Тот же SQLite 1 126 711 296 Б через NBD и nbdfuse. ace-core, CPU0, один worker nbdkit. "
        "Архивы в кэше ОС, свежий mount и соединение SQLite для каждого класса запроса. "
        "Точка использует первичный B-tree rowid, диапазон покрывает 4096 строк, "
        "агрегация группирует весь образ по PULocationID.", "",
        "В SQL-колонках указаны p50 / p99 в мс и сумма времени пяти раундов в секундах. "
        "В каждом раунде 1000 точек, 100 диапазонов, одна агрегация. "
        "p99 агрегации — максимум из пяти наблюдений. "
        "QD4 и QD16 — отдельные чтения 4 КиБ через одну асинхронную сессию libnbd. "
        "Нагрузки xz допускались по отдельности по тому же правилу нагрузки на границах.", "",
        "| Вариант | Точка | Диапазон | Агрегация | Σ SQL, с | QD4, МБ/с | QD16, МБ/с |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name in VARIANTS:
        r = results[name]
        total = sum(r[k]["sum_ns"] for k in COUNTS) / 1e9
        sql = " | ".join(fmt(r[k]) for k in COUNTS)
        lines.append(f"| {LABELS[name]} | {sql} | {total:.3f} | {r['mb_s']['4']:.2f} | {r['mb_s']['16']:.2f} |")
    labels = {"point": "точки", "range": "диапазон", "aggregate": "агрегация"}
    lines.extend(["", "## Отношения p50", "",
                  "В паре сначала fast 7, затем fast 8. zstd/fast выше 1 означает меньшую задержку fast. "
                  "Сравнение выполнено до округления.", "",
                  "| Запрос | fast/raw | zstd 3/fast | zstd 19/fast |",
                  "| --- | ---: | ---: | ---: |"])
    for kind in COUNTS:
        ratios_for = ratios[kind]
        pairs = [" / ".join(f"{r[key]:.3f}×" for r in ratios_for.values()) for key in ("fast/raw", "zstd3/fast", "zstd19/fast")]
        lines.append(f"| {labels[kind]} | {' | '.join(pairs)} |")
    lines.extend(["", f"Прогнозы P1 / P2 / P3 — {tag(p1)} / {tag(p2)} / {tag(p3)}.",
                  f"A/A PASS на fast 7. Исключено LOADED {events['LOADED']}, ожиданий WAIT {events['WAIT']}. "
                  "Все экспорты прошли граничные чтения, полный SHA-256 и PRAGMA integrity_check. "
                  "Возвращённые SQL-строки и все данные асинхронного чтения совпали с raw.", "",
                  "[Прогноз](CALIBRATION.md) · [Числа](results.json) · [Отсчёты](receipts.jsonl.gz) · "
                  "[Отсчёты xz](xz-receipts.jsonl.gz) · "
                  "[Планы запросов](query-plans.json) · [Контроль](controls.tsv) · [Хэши](EVIDENCE.sha256)", ""])
    (work / "RESULTS.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("collect", "observe", "report"))
    parser.add_argument("work", type=Path)
    parser.add_argument("args", nargs="*")
    args = parser.parse_args()
    work = args.work.resolve()
    if args.phase == "observe":
        name, round_id, *hint = args.args
        part = next((p for p in hint if p != "long"), None)
        print(json.dumps(observe(work, name, int(round_id), "long" in hint, part)))
    elif args.phase == "collect":
        collect(work)
    else:
        write_report(work)
