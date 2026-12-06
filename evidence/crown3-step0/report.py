#!/usr/bin/env python3
"""Verify CROWN-3 receipts and render Pareto and comparable-density tables."""

import argparse
from collections import Counter
import csv
from fractions import Fraction
import json
from pathlib import Path

from run import INPUTS, ROSTER, aa_gate, legacy_long, medians, observations, records


MID_FAST = tuple(f"aceapex_fast,{i}" for i in range(5, 9))
PREDICTIONS = {
    "silesia": (range(4, 6), range(6, 9), (1, 2), 2, 8),
    "devl-python": (range(4, 6), range(6, 9), (), 2, 8),
    "devl-x86": (range(2, 6), range(3, 9), (1,), Fraction(3, 2), 6),
    "devl-web": (range(3, 6), range(5, 9), (), 2, 8),
    "enwik8": (range(4, 6), range(6, 9), (1, 2), 2, 8),
}


def dominates(a, b):
    return (a["bytes"] <= b["bytes"] and a["d_us"] <= b["d_us"] and
            (a["bytes"], a["d_us"]) != (b["bytes"], b["d_us"]))


def frontier(rows):
    return {p for p, row in rows.items() if not any(dominates(other, row) for other in rows.values())}


def gap(ace, misa, n):
    feasible = [p for p, row in ace.items() if 200 * (row["bytes"] - misa["bytes"]) <= n]
    same_decode = [p for p in feasible if 100 * misa["d_us"] >= 98 * ace[p]["d_us"]]
    if not feasible:
        return "в", min(ace, key=lambda p: ace[p]["bytes"])
    if not same_decode:
        return "б", min(feasible, key=lambda p: ace[p]["d_us"])
    closest = min(same_decode, key=lambda p: ace[p]["c_us"])
    return ("а" if 100 * ace[closest]["c_us"] > 102 * misa["c_us"] else "—"), closest


def any_dominance(rows, misa_levels, fast_levels):
    return any(dominates(rows[f"misa77,{m}"], rows[f"aceapex_fast,{a}"])
               for m in misa_levels for a in fast_levels)


def load_result(path, corpus):
    log = path / "receipts.jsonl"
    evidence = observations(log)
    if sum(lane == "grid" for lane, _, _ in evidence) != 5 * len(ROSTER):
        return None
    identity = json.loads((path / "identity.json").read_text())
    size, prefix = INPUTS[corpus]
    if identity["size"] != size or not identity["input_sha256"].startswith(prefix):
        raise ValueError(f"{corpus}: input identity does not match the preregistration")
    rows = {point: medians([evidence[("grid", i, point)] for i in range(5)]) for point in ROSTER}
    events = Counter("OLD_LONG_WITHOUT_TOP" if row["status"] == "CLEAN" and legacy_long(row)
                     else row["status"] for row in records(log))
    return identity, rows, aa_gate(evidence), events


def render(base, output):
    output.mkdir(parents=True, exist_ok=True)
    lines = ["# CROWN-3, шаг 0", "",
             "EPYC 4344P, CPU0, один поток, один lzbench. Медианы пяти раундов. "
             "Ratio — доля сохранённых байтов от входа. Меньше означает плотнее. "
             "Парето считается по точным байтам и времени D.", ""]
    summaries, pending, binaries = [], [], set()
    entropy_wins = 0
    with (output / "medians.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("corpus", "point", "input_bytes", "stored_bytes", "c_us", "d_us", "pareto"))
        for corpus in INPUTS:
            result = load_result(base / corpus, corpus)
            if result is None:
                pending.append(corpus)
                continue
            identity, rows, spreads, events = result
            size = identity["size"]
            binaries.add(identity["binary_sha256"])
            ace = {point: row for point, row in rows.items() if point.startswith("aceapex_fast,")}
            pure = {point: row for point, row in rows.items() if point.startswith("misa77,")}
            entropy = {point: row for point, row in rows.items() if point.startswith("misa77ec,")}
            both_misa = pure | entropy
            pareto = frontier(rows)
            entropy_wins += min(row["bytes"] for row in entropy.values()) < ace["aceapex_fast,8"]["bytes"]
            lines.extend([f"## {corpus}", "",
                          f"SHA-256 `{identity['input_sha256']}`. A/A по C и D "
                          f"{spreads[0]:.3f}% и {spreads[1]:.3f}%. "
                          f"Отброшено по нагрузке {events['LOADED']}, ожиданий {events['WAIT']}, "
                          f"старых длинных наблюдений без top {events['OLD_LONG_WITHOUT_TOP']}.", "",
                          "| Точка | Байт | Ratio | C, МБ/с | D, МБ/с | Парето |",
                          "| --- | ---: | ---: | ---: | ---: | :---: |"])
            for point in sorted(rows, key=lambda p: (rows[p]["bytes"], rows[p]["d_us"], p)):
                row = rows[point]
                on_frontier = point in pareto
                lines.append(f"| {point} | {row['bytes']} | {row['bytes']/size:.3%} | "
                             f"{size/row['c_us']:.2f} | {size/row['d_us']:.2f} | {'да' if on_frontier else ''} |")
                writer.writerow((corpus, point, size, row["bytes"], row["c_us"], row["d_us"], on_frontier))
            lines.extend(["", "| Парето misa77 | Сопоставленный fast | Δ ratio ACE, п.п. | D ACE/misa77 | C misa77/ACE | Разрыв |",
                          "| --- | --- | ---: | ---: | ---: | :---: |"])
            categories = Counter()
            for point in sorted(frontier(both_misa), key=lambda p: (both_misa[p]["bytes"], both_misa[p]["d_us"], p)):
                misa = both_misa[point]
                category, ref = gap(ace, misa, size)
                categories[category] += 1
                match = ace[ref]
                lines.append(f"| {point} | {ref} | {100*(match['bytes']-misa['bytes'])/size:+.3f} | "
                             f"{misa['d_us']/match['d_us']:.3f}× | {match['c_us']/misa['c_us']:.3f}× | {category} |")
            summaries.append(f"{corpus} " + ", ".join(f"{key} {categories[key]}" for key in ("а", "б", "в", "—")))
            comparable = []
            for point, misa in both_misa.items():
                nearest = min(ace, key=lambda p: (abs(ace[p]["bytes"] - misa["bytes"]), p))
                match = ace[nearest]
                delta = match["bytes"] - misa["bytes"]
                if 200 * abs(delta) <= size:
                    comparable.append(f"| {point} | {nearest} | {100*delta/size:+.3f} | "
                                      f"{misa['d_us']/match['d_us']:.3f}× | {match['c_us']/misa['c_us']:.3f}× |")
            if comparable:
                lines.extend(["", "Ближайшие пары в пределах 0,50 п.п. по степени.", "",
                              "| misa77 | fast | Δ ratio ACE, п.п. | D ACE/misa77 | C misa77/ACE |",
                              "| --- | --- | ---: | ---: | ---: |", *comparable])
            wins = {p: [m for m in pure if dominates(pure[m], ace[p])] for p in ace}
            actual = [f"{p.split(',')[1]} ← " + "/".join(m.split(",")[1] for m in ms)
                      for p, ms in wins.items() if ms]
            actual_display = ", ".join(actual) or "0 точек"
            lines.extend(["", f"Доминирование чистого misa77 над fast (fast ← misa77) — {actual_display}."])
            m_levels, a_levels, safe, low, high = PREDICTIONS[corpus]
            pred = any_dominance(rows, m_levels, a_levels) and not any_dominance(rows, range(1, 7), safe)
            lines.append(f"Прогноз доминирования — {'HIT' if pred else 'MISS'}.")
            a, m = min(((a, m) for a in MID_FAST for m in pure),
                       key=lambda pair: (abs(ace[pair[0]]["bytes"] - pure[pair[1]]["bytes"]), pair))
            difference = abs(ace[a]["bytes"] - pure[m]["bytes"])
            if 200 * difference <= size:
                factor = Fraction(ace[a]["c_us"], pure[m]["c_us"])
                lines.append(f"Ближайшая пара по степени — {a} и {m}, Δ {100*difference/size:.3f} п.п., "
                             f"C misa77/ACE {float(factor):.3f}× — {'HIT' if low <= factor <= high else 'MISS'}.")
            else:
                lines.append(f"Ближайшая пара разошлась по степени на {100*difference/size:.3f} п.п. Прогноз по C без оценки.")
            lines.append("")

    if len(binaries) > 1:
        raise ValueError("the corpora were timed with different binaries")
    if summaries:
        lines[2:2] = ["**Разрыв по точкам Парето misa77** — " + " / ".join(summaries) +
                      ". Буквы обозначают разрыв по C (а), D (б) или степени (в). Прочерк означает паритет в пределах допуска.", ""]
    if pending:
        lines[2:2] = ["**Ожидают полного прогона** — " + ", ".join(pending) + ".", ""]
    if binaries:
        lines.extend([f"SHA-256 lzbench `{binaries.pop()}`.", ""])
    if summaries:
        lines.append(f"Плотнейший misa77ec превзошёл fast 8 на {entropy_wins} из {len(summaries)} завершённых наборов."
                     + ("" if pending else f" Прогноз — {'HIT' if entropy_wins >= 4 else 'MISS'}."))
    (output / "RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    render(args.runs, args.output)
