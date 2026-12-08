"""Publish a report only from a complete set of accepted runner receipts."""

import argparse
import html
import json
from pathlib import Path


RUNNERS = ("ubuntu-24.04", "ubuntu-24.04-arm", "macos-15")
AXES = {
    "region": ("1 · Persistent 4 KiB reads", (("p50", "p50 µs"), ("p99", "p99 µs"))),
    "parallel": ("2 · Parallel single-archive decompression", (("mb_s", "D MB/s"),)),
    "search": ("4 · Exact 23-mer search", (("ms", "ms per cohort"),)),
}
VERSIONS = (
    ("ACEAPEX", "90ebb29ca7f100802cec5ca57e5e2868d6c1aac6"),
    ("panvram psearch", "83a32a9b6a7fb375fa992404f59da77d9b868940"),
    ("zstd, zstd-seekable, zstdgrep, pzstd", "1.5.7 / f8745da6ff1ad1e7bab384bd1f9d742439278e99"),
    ("xz", "5.8.1 / a522a226545730551f7e7c2685fab27cf567746c"),
    ("htslib/BGZF", "1.22.1"),
    ("rapidgzip", "0.16.2"),
    ("Kanzi C++", "2.5.0 / d9066c662c17031233c482404930d772f209080a"),
    ("bsc", "3.4.0 / 4d823bc57ca1ae6d39a74b244646ee545ff0dcea"),
    ("ripgrep", "15.1.0"),
)


def rank(rows, fields):
    def costs(row):
        metrics = [-row[key] if key == "mb_s" else row[key] for key, _ in fields]
        return [row["bytes"], *metrics]

    vectors = [costs(row) for row in rows]
    return [not any(all(y <= x for x, y in zip(current, other, strict=True)) and current != other
                    for other in vectors) for current in vectors]


def markdown_table(headers, rows):
    def line(items):
        return "| " + " | ".join(map(str, items)) + " |"
    return "\n".join([line(headers), line(["---"] * len(headers)), *(line(row) for row in rows)])


def html_table(headers, rows):
    esc = html.escape
    heads = "".join(f'<th scope="col"><button type="button">{esc(str(label))}</button></th>' for label in headers)
    body = []
    for rendered, raw in rows:
        cells = "".join(f'<td data-key="{esc(str(key), quote=True)}">{esc(str(item))}</td>'
                        for item, key in zip(rendered, raw, strict=True))
        body.append("<tr>" + cells + "</tr>")
    return "<table><thead><tr>" + heads + "</tr></thead><tbody>" + "".join(body) + "</tbody></table>"


def render(receipts):
    md = ["# Compressed Access Benchmark"]
    page = ["<h1>Compressed Access Benchmark</h1>"]
    note = ("Results use deterministic synthetic inputs and warm files. Compare rows within a runner and worker count. "
            "Four workers on the three-vCPU macOS runner request four workers on three vCPUs. "
            "The axis 4 panvram footprint includes the reference. Axis 2 timings include process startup, input and output.")
    md.append(note)
    page.append(f"<p>{html.escape(note)}</p>")
    forecast = (
        ["1", "≥15% p50 spread on at least one runner", "85%", any(r["axes"]["region"]["accepted"] for r in receipts)],
        ["2", "≥15% scaling from one to four workers on at least one Linux runner", "75%",
         any(r["axes"]["parallel"]["accepted"] for r in receipts if r["runner"].startswith("ubuntu"))],
        ["4", "≥15% exact-search time spread on at least one runner", "90%", any(r["axes"]["search"]["accepted"] for r in receipts)],
    )
    forecast_rows = [[*row[:3], "HIT" if row[3] else "MISS"] for row in forecast]
    gates = []
    for receipt in receipts:
        for axis, label in zip(AXES, ("1", "2", "4"), strict=True):
            outcome = receipt["axes"][axis]
            gates.append([receipt["runner"], label, f"{outcome['aa'][-1]['gap']:.2%}",
                          f"{outcome['effect']:+.2%}", "Published" if outcome["accepted"] else "Screened out"])

    def table(title, headers, rows):
        md.extend(["## " + title, markdown_table(headers, rows)])
        page.extend(["<h2>" + html.escape(title) + "</h2>", html_table(headers, [(row, row) for row in rows])])

    table("Forecast vs. first accepted run", ("Axis", "Forecast", "Probability", "Fact"), forecast_rows)
    table("A/A and pilot screen", ("Runner", "Axis", "A/A gap", "Measured difference", "Outcome"), gates)
    for axis, (title, fields) in AXES.items():
        md.append(f"## {title}")
        page.append(f"<h2>{html.escape(title)}</h2>")
        for receipt in receipts:
            runner = receipt["runner"]
            outcome = receipt["axes"][axis]
            if not outcome["accepted"]:
                continue
            for workers in ((1, 2, 4) if axis == "parallel" else (None,)):
                selection = [row for row in outcome["rows"] if row.get("workers") == workers]
                label = runner if workers is None else f"{runner} · {workers} worker{'s' if workers != 1 else ''}"
                headers = ["Codec", "Stored bytes", *(label for _, label in fields), "Pareto"]
                rows = []
                for row, pareto in zip(selection, rank(selection, fields), strict=True):
                    keys = [row["codec"], row["bytes"], *(row[key] for key, _ in fields), int(pareto)]
                    display = [row["codec"], f"{row['bytes']:,}", *(f"{row[key]:.3f}" for key, _ in fields), "Yes" if pareto else ""]
                    rows.append((display, keys))
                md.extend([f"### {label}", markdown_table(headers, [display for display, _ in rows])])
                page.extend([f"<h3>{html.escape(label)}</h3>", html_table(headers, rows)])
    table("Pinned competitors", ("Tool", "Version or commit"), VERSIONS)
    table("Runner receipts", ("Runner", "OS / architecture", "vCPUs", "grep backend", "24 MiB fixture SHA-256"),
          [(r["runner"], r["platform"], r["cpus"], r["grep"], r["input_sha256"]) for r in receipts])
    return "\n\n".join(md) + "\n", "\n".join(page)


SHELL = """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Compressed Access Benchmark</title>
<style>
body{font:16px system-ui,sans-serif;max-width:72rem;margin:2rem auto;padding:0 1rem;color:#182432;background:#fff}
table{border-collapse:collapse;width:100%;margin:0 0 1.5rem;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
td,th{padding:.5rem .7rem;border-bottom:1px solid #c8d4df;text-align:left}
thead{background:#eaf0f5}tr:has(td:last-child[data-key="1"]){background:#e7f7ed}
button{background:transparent;color:inherit;border:0;padding:0;text-align:left;font:inherit;font-weight:700;cursor:pointer}
button:focus-visible{outline:2px solid #006599}th[aria-sort="ascending"] button::after{content:" ↑"}th[aria-sort="descending"] button::after{content:" ↓"}
</style><body>
"""
SORT = """<script>
for (const table of document.querySelectorAll("table")) {
  const heads = [...table.tHead.rows[0].cells];
  heads.forEach((head, col) => head.firstElementChild.addEventListener("click", () => {
    const reverse = head.getAttribute("aria-sort") === "ascending";
    heads.forEach(h => h.removeAttribute("aria-sort"));
    head.setAttribute("aria-sort", reverse ? "descending" : "ascending");
    const body = table.tBodies[0], rows = [...body.rows];
    rows.sort((a, b) => {
      const av = a.cells[col].dataset.key, bv = b.cells[col].dataset.key;
      const numbers = av !== "" && bv !== "" && Number.isFinite(Number(av)) && Number.isFinite(Number(bv));
      const order = numbers ? Number(av) - Number(bv) : av.localeCompare(bv, undefined, {numeric:true});
      return reverse ? -order : order;
    });
    rows.forEach(row => body.append(row));
  }));
}
</script></body></html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    receipts = sorted((json.loads(path.read_text()) for path in args.input.rglob("receipt.json")),
                      key=lambda row: RUNNERS.index(row["runner"]))
    if tuple(r["runner"] for r in receipts) != RUNNERS or len({r["input_sha256"] for r in receipts}) != 1:
        raise ValueError("Missing runner or inconsistent benchmark input")
    for receipt in receipts:
        if receipt["mode"] != "time" or set(receipt["axes"]) != set(AXES):
            raise ValueError("Missing timing or axis receipt")
        for axis in receipt["axes"].values():
            gap = axis["aa"][-1]["gap"]
            if not 0 <= gap <= 0.05 or axis["accepted"] != (axis["effect"] >= 0.15 and axis["effect"] > gap):
                raise ValueError("A/A or screen receipt failed validation")
    md, page = render(receipts)
    args.output.mkdir()
    (args.output / "TABLE.md").write_text(md, encoding="utf-8")
    (args.output / "index.html").write_text(SHELL + page + SORT, encoding="utf-8")
    (args.output / "results.json").write_text(json.dumps(receipts, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
