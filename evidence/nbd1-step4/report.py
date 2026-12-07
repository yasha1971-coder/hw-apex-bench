#!/usr/bin/env python3
"""Verify the stored TCP comparison and render results without new timings."""

from collections import Counter
import json
from pathlib import Path
import sys

import probe
from run_step4 import QUEUE_PAYLOAD, WORKLOADS, aa_gate, reduce_lane, step0, tcp, verified, verify_controls

NAMES = {"raw": "raw", "ace7": "ACEAPEX fast 7", "zstd3": "zstd-seekable 3", "xz64": "xz 64 КиБ"}
LINKS = {"10g": "10 Гбит/с", "1g": "1 Гбит/с", "1g-rtt": "1 Гбит/с + 0,20 мс RTT",
         "100m": "100 Мбит/с"}


def tag(value):
    return "HIT" if value else "MISS"


def speedups(table):
    out = {}
    for profile, exports in table.items():
        raw = exports["raw"]
        out[profile] = {}
        for variant in tcp.VARIANTS[1:]:
            other = exports[variant]
            row = {kind: raw[kind]["p50_ns"] / other[kind]["p50_ns"] for kind in WORKLOADS[:-1]}
            row["qd16"] = other["qd16"]["mb_s"] / raw["qd16"]["mb_s"]
            out[profile][variant] = row
    return out


def forecasts(result, ratios):
    p1 = all(value < 1.05 for exports in ratios.values() for row in exports.values() for value in row.values())
    slow = [result["100m"][e] for e in ("raw", "ace7", "zstd3")]
    ag = [r["aggregate"]["p50_ns"] for r in slow]
    qd = [r["qd16"]["mb_s"] for r in slow]
    p2 = max(ag) / min(ag) <= 1.05 and max(qd) / min(qd) <= 1.10
    qd_spreads = {}
    deltas = {}
    for profile, exports in result.items():
        tx = [v["qd16"]["tx_bytes"] for v in exports.values()]
        qd_spreads[profile] = max(tx) / min(tx) - 1
    for variant in tcp.VARIANTS:
        before = result["1g"][variant]["point"]["p50_ns"]
        after = result["1g-rtt"][variant]["point"]["p50_ns"]
        deltas[variant] = (after - before) / 1e6
    p3 = max(qd_spreads.values()) < 0.05 and min(deltas.values()) >= 0.15
    xz = ratios["100m"]["xz64"]["point"] <= 1 / 1.5
    return {"P1": tag(p1), "P2": tag(p2), "P3": tag(p3), "XZ": tag(xz)}, qd_spreads, deltas


def render(work):
    verify_controls(work)
    channels = probe.verify(work)
    ledger = work / "receipts.jsonl"
    samples = verified(ledger)
    aa = {p: aa_gate(samples, p) for p in tcp.PROFILES}
    if any(v["fraction"] > v["limit"] for checks in aa.values() for v in checks.values()):
        raise ValueError("the A/A control did not pass")
    result = {p: {e: {k: reduce_lane(samples, "grid", p, e, k) for k in WORKLOADS}
                  for e in tcp.VARIANTS} for p in tcp.PROFILES}
    ratios = speedups(result)
    status, qd_spreads, deltas = forecasts(result, ratios)
    receipts = step0.ledger(ledger)
    events = Counter(r["status"] for r in receipts)
    xz_series = [row for row in receipts if row["status"] == "CLEAN" and "group_results" in row]
    payload = {"result": result, "speedup_vs_raw": ratios, "aa": aa, "channel_controls": channels,
               "qd16_tx_spread": qd_spreads, "added_point_p50_ms": deltas,
               "predictions": status, "events": events, "qd16_reply_payload_bytes": QUEUE_PAYLOAD,
               "xz_long_series": xz_series}
    (work / "results.json").write_text(json.dumps(payload, indent=2) + "\n")
    lines = [
        "# NBD-1, шаг 4", "",
        "Тот же SQLite 1 126 711 296 Б, те же SQL-трассы и QD16 по TCP через 127.0.0.1. "
        "Ace-core, CPU0, один worker nbdkit, файлы в кэше ОС, независимый loopback с tc netem.", "",
        "Отношения больше единицы означают выигрыш сжатого образа. Для SQL это p50 raw / p50 варианта. "
        "Для QD16 это пропускная способность варианта / raw. Сравнение выполнено до округления.", "",
        "| Канал | Экспорт | Точки | Диапазон | Агрегация | QD16 |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    for profile, exports in ratios.items():
        for variant, values in exports.items():
            lines.append(f"| {LINKS[profile]} | {NAMES[variant]} | " +
                         " | ".join(f"{values[k]:.4f}×" for k in WORKLOADS) + " |")
    lines += ["", "## Абсолютные числа", "",
              "В SQL-колонках указаны p50 / p99 в мс и сумма времени пяти раундов в секундах. "
              "p99 агрегации — максимум из пяти наблюдений. "
              "TCP TX считает байты loopback вместе с заголовками, ACK и открытием соединения.",
              "", "| Канал | Экспорт | Точки | Диапазон | Агрегация | QD16, МБ/с | TCP TX QD16, Б |",
              "| --- | --- | ---: | ---: | ---: | ---: | ---: |"]
    for profile, exports in result.items():
        for variant, values in exports.items():
            values_sql = " | ".join(
                f"{values[k]['p50_ns']/1e6:.3f} / {values[k]['p99_ns']/1e6:.3f} · {values[k]['sum_ns']/1e9:.3f}"
                for k in WORKLOADS[:-1])
            qd = values["qd16"]
            lines.append(f"| {LINKS[profile]} | {NAMES[variant]} | {values_sql} | "
                         f"{qd['mb_s']:.3f} | {qd['tx_bytes']} |")
    lines += ["", f"Каждый QD16-раунд запросил и побайтно сверил {QUEUE_PAYLOAD:,} Б полезных NBD-ответов. "
              f"На одном канале разброс медианных TCP TX между экспортами составил не более {max(qd_spreads.values()):.2%}.",
              "", "## Контроль канала и вердикты", "",
              "| Канал | TCP bulk, Гбит/с | RTT, мс | Максимум A/A |",
              "| --- | ---: | ---: | ---: |"]
    for profile in tcp.PROFILES:
        channel = channels[profile]
        spread = max(v["fraction"] for v in aa[profile].values())
        lines.append(f"| {LINKS[profile]} | {channel['payload_bps']/1e9:.4f} | "
                     f"{channel['median_rtt_ms']:.3f} | {spread:.2%} |")
    lines += ["", f"Прогнозы P1 / P2 / P3 / XZ — {' / '.join(status.values())}. "
              f"Отброшено LOADED {events['LOADED']}, ожиданий WAIT {events['WAIT']}. "
              "Четыре TCP-экспорта прошли SHA-256 и PRAGMA integrity_check. Граничные чтения "
              "совпали и под каждым профилем. Сравнены все SQL-строки и все данные QD16. "
              "В принятых сериях потерь qdisc не было.", ""]
    for batch in xz_series:
        lines += [f"Агрегации xz на 100 Мбит/с — {len(batch['rounds'])} отдельных таймеров "
                  f"в одной серии длительностью {batch['duration_ns']/1e9:.1f} с. "
                  f"Допуск длительной серии — load1 на старте {batch['start']['loadavg'].split()[0]}, "
                  "посторонних процессов выше 10% CPU на обеих границах нет.", ""]
    lines += [
              "[Прогноз](CALIBRATION.md) · [Числа](results.json) · [Отсчёты](receipts.jsonl.gz) · "
              "[Контроль каналов](channel-receipts.jsonl.gz) · [Проверка TCP-образов](controls.tsv) · "
              "[Хэши](EVIDENCE.sha256)", ""]
    (work / "RESULTS.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    render(Path(sys.argv[1]).resolve())
