"""Validate and render the axis 9 and axis 10 evidence."""

import argparse
import json
import math
import re
import statistics
from pathlib import Path

from report import AA_ATTEMPTS, AA_LIMIT, REGION_CODECS, RUNNERS, html_table, markdown_table, region_fronts, SHELL, SORT


THREADS = (1, 2, 4, 8)
CODECS = {
    "ACEAPEX fast 3": THREADS, "ACEAPEX interactive 2": THREADS, "zstd 3": THREADS,
    "zstd-seekable 3": (1,), "xz 3": THREADS, "BGZF 3": THREADS, "refrel3": THREADS,
    "SDSL FM-index": (1,), "rapidgzip": (),
}
CORPORA = ("hg38 chr1", "T2T chr1")
GRID = (4096, 16384, 65536)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def valid_archive(row):
    return (type(row["bytes"]) is int and row["bytes"] > 0 and
            re.fullmatch(r"[0-9a-f]{64}", row["sha256"]) is not None)


def validate_region(corpus, runner):
    cells = corpus["cells"]
    require(len(cells) == len(GRID), "incomplete region grid")
    for g, cell in zip(GRID, cells, strict=True):
        offsets = cell["offsets"]
        require(len(offsets) == 256 and offsets == cells[0]["offsets"] and
                all(0 <= start <= corpus["input_bytes"] - 4096 for start in offsets), "region offsets fail")
        rows = cell["rows"]
        attempts = cell["aa"]
        require(0 < len(attempts) <= AA_ATTEMPTS, "region A/A attempts incomplete")
        for attempt in attempts:
            a, b = attempt["a"], attempt["b"]
            require(len(a) == len(b) == 5 and all(math.isfinite(n) and n > 0 for n in a + b),
                    "region A/A timings invalid")
            ma, mb = statistics.median(a), statistics.median(b)
            require(attempt["gap"] == abs(ma - mb) / ((ma + mb) / 2), "region A/A gap differs")
        require(all(a["gap"] > AA_LIMIT for a in attempts[:-1]), "region A/A repeated after passing")
        if cell.get("status") == "aa_noise":
            require(set(cell) == {"status", "g", "aa", "offsets", "rows"} and
                    runner == "macos-15" and cell["g"] == g and rows == [] and
                    len(attempts) == AA_ATTEMPTS and attempts[-1]["gap"] > AA_LIMIT,
                    "invalid region A/A omission")
            continue
        require("status" not in cell and attempts[-1]["gap"] <= AA_LIMIT, "region A/A fails")
        require(len(rows) == len(REGION_CODECS) and {row["codec"] for row in rows} == set(REGION_CODECS),
                "incomplete region codec roster")
        for row in rows:
            require(row["g"] == g and row["request"] == 4096 and row["bytes"] > 0 and
                    row["stored_pct"] == 100 * row["bytes"] / corpus["input_bytes"], "region size receipt differs")
            require(len(row["work"]) == 256 and all(len(pair) == 2 and all(type(n) is int and n >= 0 for n in pair)
                    for pair in row["work"]) and row["archive_bytes"] == statistics.median(pair[0] for pair in row["work"])
                    and row["decoded_bytes"] == statistics.median(pair[1] for pair in row["work"]),
                    "region work receipt differs")
            series = row["ns"]
            require(len(series) == 5 and all(len(batch) == 256 and all(type(n) is int and n > 0 for n in batch)
                    for batch in series), "region timing receipt differs")
            require(row["p50"] == statistics.median(map(statistics.median, series)) / 1000 and
                    row["p99"] == statistics.median(sorted(batch)[math.ceil(len(batch) * .99) - 1]
                                                       for batch in series) / 1000, "region quantiles differ")


def validate(receipts):
    require(tuple(row["runner"] for row in receipts) == RUNNERS, "missing or duplicate runner")
    for field in ("input_sha256", "reference_sha256"):
        require(len({r["axis9"][field] for r in receipts}) == 1, "reproducibility inputs differ")
    for r in receipts:
        rows = r["axis9"]["rows"]
        require(set(rows) == set(CODECS), "archive encoder roster differs")
        for name, settings in CODECS.items():
            item = rows[name]
            require(set(item["threads"]) == {str(v) for v in settings} and
                    all(valid_archive(archive) for archive in item["threads"].values()), "thread receipt incomplete")
            require((valid_archive(item["repeat1"]) if settings else item["repeat1"] is None),
                    "one-thread control missing")
        require(set(r["axis10"]) == set(CORPORA), "chromosome receipt incomplete")
        for corpus in r["axis10"].values():
            validate_region(corpus, r["runner"])
    for name in CORPORA:
        inputs = {(r["axis10"][name]["input_sha256"], r["axis10"][name]["input_bytes"]) for r in receipts}
        require(len(inputs) == 1, "chromosome inputs differ across runners")


def reproducibility_rows(receipts):
    for name, settings in CODECS.items():
        entries = [r["axis9"]["rows"][name] for r in receipts]
        aliases = {}

        def label(archive):
            key = (archive["bytes"], archive["sha256"])
            return aliases.setdefault(key, chr(ord("A") + len(aliases)))

        if not settings:
            yield [name, *["Reader only"] * 3, "—"]
            continue
        cells = []
        for entry in entries:
            runs = entry["threads"]
            repeat = "A/A equal" if runs["1"] == entry["repeat1"] else f"A/A differs ({label(entry['repeat1'])})"
            sizes = "; ".join(f"{t}: {label(runs[str(t)])} {runs[str(t)]['bytes']:,} B" for t in settings)
            cells.append(sizes + f" · {repeat}")
        across = [f"{t}: {'equal' if entries[0]['threads'][str(t)] == entries[1]['threads'][str(t)] == entries[2]['threads'][str(t)] else 'different'}"
                  for t in settings]
        yield [name, *cells, "; ".join(across)]


def render(receipts, fronts_only=False):
    md = ["# BENCH-AUTO-3 · axes 9 and 10"]
    page = ["<h1>BENCH-AUTO-3 · axes 9 and 10</h1>"]

    def table(title, headers, rows):
        rows = list(rows)
        md.extend(["## " + title, markdown_table(headers, rows)])
        page.extend([f"<h2>{title}</h2>", html_table(headers, [(row, row) for row in rows])])

    interpret = ("Archive letters identify equal byte counts and SHA-256 within a codec across the table. Numbers before "
                 "the colon are requested threads. Single-thread writers list only 1. Both Pareto fronts compare complete "
                 "stored bytes and latency within the same chromosome and runner.")
    md.append(interpret)
    page.append(f"<p>{interpret}</p>")
    headers = ("Writer / reader", *RUNNERS, "Across runners at the same thread count")
    table("9 · Archive reproducibility", headers, reproducibility_rows(receipts))

    fast = [r["axis9"]["rows"]["ACEAPEX fast 3"]["threads"] for r in receipts]
    fast_hit = all(a[str(t)] == fast[0]["1"] for a in fast for t in THREADS)
    xz = [r["axis9"]["rows"]["xz 3"]["threads"] for r in receipts]
    xz_hit = all(a["1"] != a["2"] for a in xz)
    both_profiles = 0
    smaller = 0
    incomplete = False
    for r in receipts:
        spans = []
        for corpus in CORPORA:
            info = r["axis10"][corpus]
            held = [entry for entry in info["cells"] if entry.get("status") == "aa_noise"]
            incomplete |= bool(held)
            points = [row for entry in info["cells"] for row in entry["rows"]]
            fronts = [(False, False)] * len(points) if held else region_fronts(points)
            paired = list(zip(points, fronts, strict=True))
            p50_front = {q["codec"] for q, (p50, _) in paired if p50}
            spans.append({"aceapex", "aceapex-interactive"} <= p50_front)
            middle = {q["codec"]: q["bytes"] for q in points if q["g"] == 16384}
            if middle:
                smaller += 2 * middle["aceapex-interactive"] < middle["aceapex"]
            headers = ("Reader", "Block KiB", "Stored bytes incl. index", "Stored % of raw", "p50 µs", "p99 µs",
                       "Compressed B/read", "Decoded B/read", "Pareto p50", "Pareto p99")
            rows = [[REGION_CODECS[row["codec"]], row["g"] // 1024, row["bytes"], f'{row["stored_pct"]:.3f}',
                     f'{row["p50"]:.3f}', f'{row["p99"]:.3f}', row["archive_bytes"], row["decoded_bytes"],
                     "Yes" if p50 else "", "Yes" if p99 else ""]
                    for row, (p50, p99) in paired if not fronts_only or p50 or p99]
            for entry in held:
                gaps = ", ".join(f'{a["gap"]:.2%}' for a in entry["aa"])
                rows.append([f"Timing withheld: A/A {gaps}. Pareto pending for this grid.",
                             entry["g"] // 1024, *["—"] * 8])
            table(f"10 · {corpus} · {r['runner']} · 4 KiB reads", headers, rows)
        both_profiles += all(spans)
    table("Forecast vs. evidence", ("Forecast", "Probability", "Verdict"), (
        ("ACEAPEX fast 3 identical at all thread counts and all runners", "85%", "HIT" if fast_hit else "MISS"),
        ("xz 1 vs 2 differs on every runner", "95%", "HIT" if xz_hit else "MISS"),
        ("Both ACEAPEX profiles on both chr1 size/p50 fronts on at least two runners", "75%",
         "INCOMPLETE (A/A)" if incomplete else f"{'HIT' if both_profiles >= 2 else 'MISS'} ({both_profiles}/3)"),
        ("Interactive 16 KiB less than half the fast bytes on both genomes", "90%",
         "INCOMPLETE (A/A)" if incomplete else f"{'HIT' if smaller == 6 else 'MISS'} ({smaller}/6)"),
    ))
    return "\n\n".join(md) + "\n", "\n".join(page)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    receipts = sorted((json.loads(p.read_text(encoding="utf-8")) for p in args.input.rglob("receipt.json")),
                      key=lambda r: RUNNERS.index(r["runner"]))
    validate(receipts)
    args.output.mkdir()
    md, page = render(receipts)
    (args.output / "TABLE.md").write_text(md, encoding="utf-8")
    (args.output / "SUMMARY.md").write_text(render(receipts, fronts_only=True)[0], encoding="utf-8")
    (args.output / "index.html").write_text(SHELL + page + SORT, encoding="utf-8")
    (args.output / "results.json").write_text(json.dumps(receipts, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
