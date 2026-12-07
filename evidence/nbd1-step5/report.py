#!/usr/bin/env python3
"""Render qualified cold-storage observations, retaining counters before rounding."""

from collections import Counter
import json
from pathlib import Path
import sys

from run_step5 import EXPORTS, KINDS, RATES, aa_gate, ledger, reduce_lane, validate_controls, verified, verified_probes

NAMES = {"raw": "raw", "ace7": "ACEAPEX fast 7", "zstd3": "zstd-seekable 3"}
TASKS = {"point": "Точки", "range": "Диапазон", "aggregate": "Агрегация"}


def tag(ok):
    return "HIT" if ok else "MISS"


def spaced(number):
    return f"{int(number):,}".replace(",", " ")


def render(work):
    control = validate_controls(work)
    probes = verified_probes(work)
    if probes.keys() != set(RATES):
        raise ValueError("the read-rate controls are incomplete")
    path = work / "receipts.jsonl"
    data = verified(path)
    aa = {r: aa_gate(data, r) for r in RATES}
    if any(v["fraction"] > v["limit"] for ranges in aa.values() for v in ranges.values()):
        raise ValueError("the A/A control did not pass")
    values = {r: {e: {k: reduce_lane(data, "grid", r, e, k) for k in KINDS} for e in EXPORTS} for r in RATES}
    ratios = {}
    for rate, exports in values.items():
        ratios[rate] = {k: exports["raw"][k]["p50_ns"] / exports["ace7"][k]["p50_ns"] for k in KINDS}
    verdicts = {
        "P1": tag(1.20 <= ratios[RATES[0]]["aggregate"] <= 1.80 and
                  1.05 <= ratios[RATES[1]]["aggregate"] <= 1.50),
        "P2": tag(all(1 < ratios[r]["range"] < 2 for r in RATES)),
        "P3": tag(all(ratios[r]["point"] < 1 and values[r]["ace7"]["point"]["query_device_bytes"] >
                      values[r]["raw"]["point"]["query_device_bytes"] for r in RATES)),
        "P4": tag(all(values[r]["ace7"]["aggregate"]["query_device_bytes"] <
                      0.55 * values[r]["raw"]["aggregate"]["query_device_bytes"] for r in RATES)),
    }
    events = Counter(r["status"] for r in ledger(path))
    payload = {"results": values, "raw_over_fast7_p50": ratios, "aa": aa, "io_max_probes": probes,
               "predictions": verdicts, "events": events, "archive_controls": control}
    (work / "results.json").write_text(json.dumps(payload, indent=2) + "\n")
    lines = [
        "# NBD-1, шаг 5", "",
        "Исходный SQLite шага 3 и те же SQL-ответы. Локальный Unix NBD в KVM-госте "
        "на ace-core CPU0, один vCPU. Ограничение cgroup v2 io.max задано на чтение "
        "выделенного virtio-диска с ext4. QEMU открывает образ диска с cache=none.",
        "", "Время — p50 запросов в миллисекундах. Отношение выше 1× означает выигрыш fast 7. "
        "Столбцы байтов содержат медиану чтений устройства за целую SQL-серию, включая "
        "настройку SQLite и упреждающее чтение, после второго сброса кэша. "
        "Серия — 1000 точек, 100 диапазонов по 4096 строк или одна полная агрегация.",
        "", "| Лимит, МБ/с | Запрос | raw, мс | fast 7, мс | zstd 3, мс | raw / fast 7 | raw, Б | fast 7, Б | zstd 3, Б |",
        "| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for rate in RATES:
        for kind in KINDS:
            stats = [values[rate][export][kind] for export in EXPORTS]
            timing = " | ".join(f"{row['p50_ns']/1e6:.3f}" for row in stats)
            read = " | ".join(spaced(row["query_device_bytes"]) for row in stats)
            lines.append(f"| {rate//10**6} | {TASKS[kind]} | {timing} | {ratios[rate][kind]:.4f}× | {read} |")
    lines.extend(["", "## Открытие архива", "",
                  "Холодное открытие измерено отдельно, перед вторым сбросом кэша. "
                  "Индекс сжатого архива остаётся в памяти. Каждый SQL-сценарий начинается с "
                  "нулевого числа резидентных страниц файла архива по mincore.",
                  "", "| Лимит, МБ/с | Запрос | Экспорт | Открытие, мс | Открытие, Б | Суммарно, Б | p99 SQL, мс |",
                  "| ---: | --- | --- | ---: | ---: | ---: | ---: |"])
    for rate in RATES:
        for kind in KINDS:
            for export in EXPORTS:
                r = values[rate][export][kind]
                lines.append(f"| {rate//10**6} | {TASKS[kind]} | {NAMES[export]} | {r['startup_ns']/1e6:.3f} | "
                             f"{spaced(r['startup_device_bytes'])} | {spaced(r['total_device_bytes'])} | {r['p99_ns']/1e6:.3f} |")
    lines.extend(["", "p99 агрегации — максимум пяти наблюдений.", "",
                  "## Арбитр", "",
                  "Контрольное последовательное чтение подтвердило " +
                  " и ".join(f"{probes[r]['bps']/1e6:.2f} МБ/с" for r in RATES) + ".",
                  "A/A прошёл на обеих полосах. SHA-256 архива и восстановленного образа, "
                  "граничные чтения, PRAGMA integrity_check и все SQL-ответы совпали с эталонами. "
                  "Байты cgroup и счётчики секторов устройства сверены в каждой серии.",
                  f"Прогнозы P1 / P2 / P3 / P4 — {' / '.join(verdicts.values())}. "
                  f"Отброшено LOADED {events['LOADED']}, ожиданий WAIT {events['WAIT']}.", "",
                  "[Прогноз](CALIBRATION.md) · [Точные числа](results.json) · [Отсчёты](receipts.jsonl.gz) · "
                  "[Контроль io.max](io-probes.jsonl) · [Контроль SQLite](controls.tsv) · [SHA-256](EVIDENCE.sha256)", ""])
    (work / "RESULTS.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    render(Path(sys.argv[1]).resolve())
