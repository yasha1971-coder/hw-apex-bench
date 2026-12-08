"""Publish a report only from a complete set of accepted runner receipts."""

import argparse
import html
import json
import os
import statistics
from pathlib import Path


RUNNERS = ("ubuntu-24.04", "ubuntu-24.04-arm", "macos-15")
AXES = {
    "region": ("1 · Persistent 4 KiB reads", (("p50", "p50 µs"), ("p99", "p99 µs"))),
    "parallel": ("2 · Parallel single-archive decompression", (("mb_s", "D MB/s"),)),
    "search": ("4 · Exact 23-mer search", (("total100_ms", "Setup + 100, ms"),)),
}
VERSIONS = (
    ("ACEAPEX", "90ebb29ca7f100802cec5ca57e5e2868d6c1aac6"),
    ("panvram psearch", "83a32a9b6a7fb375fa992404f59da77d9b868940"),
    ("zstd, zstd-seekable", "1.5.7 / f8745da6ff1ad1e7bab384bd1f9d742439278e99"),
    ("refrel3 v1 encoder", "d68995137cd26689b266964828a7cd79a1588293"),
    ("xz", "5.8.1 / a522a226545730551f7e7c2685fab27cf567746c"),
    ("htslib/BGZF", "1.22.1"),
    ("rapidgzip", "0.16.2"),
    ("ripgrep", "15.1.0"),
)
PARALLEL_VERSIONS = (
    ("pzstd", "1.5.7 / f8745da6ff1ad1e7bab384bd1f9d742439278e99"),
    ("Kanzi C++", "2.5.0 / d9066c662c17031233c482404930d772f209080a"),
    ("bsc", "3.4.0 / 4d823bc57ca1ae6d39a74b244646ee545ff0dcea"),
)
FM_VERSION = ("SDSL-lite FM-index (GPL-3.0-or-later)", "2.1.1 / 0546faf0552142f06ff4b201b671a5769dd007ad")


def rank(rows, fields):
    def costs(row):
        metrics = [-row[key] if key == "mb_s" else row[key] for key, _ in fields]
        return [row["bytes"], *metrics]

    vectors = [costs(row) for row in rows]
    return [not any(all(y <= x for x, y in zip(current, other, strict=True)) and current != other
                    for other in vectors) for current in vectors]


def markdown_table(headers, rows):
    def line(items):
        return "| " + " | ".join(str(item).replace("|", "\\|") for item in items) + " |"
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
    active_axes = receipts[0]["axes"]
    parallel = "parallel" in active_axes
    fm_enabled = any(r["codec"] == "SDSL FM-index" for r in active_axes["search"]["rows"])
    note = ("Search uses all of UCSC hg38 chr22, with hg19 chr22 as panvram's reference. Files are warm. "
            "Compare rows within a runner.")
    if "region" in active_axes:
        note += (" Region uses 4 KiB requests on the deterministic 24 MiB fixture, equal independent block sizes, "
                 "one open reader and the compressed archive in RAM. Compressed bytes use the reader boundary, "
                 "or block payload spans for ACEAPEX's direct pointers. Decoded bytes include decoder output before "
                 "clipping and any extra decoded blocks fetched by the reader.")
    if parallel:
        note += (" Parallel decoding uses the same fixture. Axis 2 main timings include process startup, input and output. "
                 "The macOS runner has three vCPUs. RAM-copy MB/s counts one-direction useful bytes.")
    if fm_enabled:
        note += (" FM-index build time is one-time setup. Loading a saved index precedes each query series. "
                 "Extract uses three 4 KiB locations and excludes load and query time.")
    md.append(note)
    page.append(f"<p>{html.escape(note)}</p>")
    counts = {axis: 0 for axis in AXES}
    fm_hits = 0
    for receipt in receipts:
        axes = receipt["axes"]
        if "region" in axes:
            region = {r["codec"]: r["p50"] for r in axes["region"]["rows"] if r["g"] == 65536}
            counts["region"] += region["rapidgzip"] > region["zstd"]
        if parallel:
            p = axes["parallel"]
            rates = {r["workers"]: r["mb_s"] for r in p["rows"] if r["codec"] == "aceapex"}
            counts["parallel"] += (len(p["ace_audit"]["4"]["worker_cpu_ns"]) == 4 and rates[4] / rates[1] < 1.5
                                   and statistics.median(p["copy_mb_s"]["4"]) > rates[4])
        s = {r["codec"]: r for r in axes["search"]["rows"]}
        raw_is_first = s["rg (raw)"]["queries_ms"]["100"] == min(
            r["queries_ms"]["100"] for name, r in s.items() if name != "SDSL FM-index"
        )
        counts["search"] += (raw_is_first and s["panvram parse"]["total100_ms"] <
                             max(s[c]["total100_ms"] for c in ("zstdcat | rg", "xzcat | rg")))
        if fm_enabled:
            fm_hits += 10 * s["SDSL FM-index"]["queries_ms"]["100"] <= s["rg (raw)"]["queries_ms"]["100"]
    forecasts = (
        ("1", "region", "At 64 KiB, rapidgzip p50 above zstd-seekable on at least two runners", "85%"),
        ("2", "parallel", "Four ACEAPEX threads active, 4/1 below 1.5×, and faster RAM copy on at least two runners", "85%"),
        ("4", "search", "Panvram beats a streaming pipeline and raw rg leads at 100 queries on at least two runners", "70%"),
    )
    forecast_rows = [[number, forecast, probability, f"{'HIT' if counts[axis] >= 2 else 'MISS'} ({counts[axis]}/3)"]
                     for number, axis, forecast, probability in forecasts if axis in active_axes]
    if fm_enabled:
        forecast_rows.append(["4", "FM-index 100-query time ≤ 0.1× raw rg on at least two runners",
                              "90%", f"{'HIT' if fm_hits >= 2 else 'MISS'} ({fm_hits}/3)"])
    gates = []
    for receipt in receipts:
        for label, axis, _, _ in forecasts:
            if axis not in active_axes:
                continue
            outcome = receipt["axes"][axis]
            gates.append([receipt["runner"], label, f"{outcome['aa'][-1]['gap']:.2%}",
                          f"{outcome['effect']:+.2%}", "Published" if outcome["accepted"] else "Screened out"])

    def table(title, headers, rows):
        md.extend(["## " + title, markdown_table(headers, rows)])
        page.extend(["<h2>" + html.escape(title) + "</h2>", html_table(headers, [(row, row) for row in rows])])

    table("Forecast vs. run", ("Axis", "Forecast", "Probability", "Fact"), forecast_rows)
    table("A/A and pilot screen", ("Runner", "Axis", "A/A gap", "Measured difference", "Outcome"), gates)
    for axis, (title, fields) in AXES.items():
        if axis not in active_axes:
            continue
        md.append(f"## {title}")
        page.append(f"<h2>{html.escape(title)}</h2>")
        for receipt in receipts:
            runner = receipt["runner"]
            outcome = receipt["axes"][axis]
            if not outcome["accepted"]:
                continue
            groups = {"parallel": (1, 2, 4), "region": (4096, 16384, 65536), "search": (None,)}
            for group in groups[axis]:
                label = runner
                selection = outcome["rows"]
                row_fields = fields
                if axis == "parallel":
                    selection = [row for row in selection if row["workers"] == group]
                    label += f" · {group} worker{'s' if group != 1 else ''}"
                    baseline = {r["codec"]: r["mb_s"] for r in outcome["rows"] if r["workers"] == 1}
                    row_fields = (*fields, ("scaling", "× vs. one worker"))
                    selection = [r | {"scaling": r["mb_s"] / baseline[r["codec"]]} for r in selection]
                elif axis == "region":
                    selection = [row for row in selection if row["g"] == group]
                    label += f" · g={group // 1024} KiB"
                    row_fields = (*fields, ("archive_bytes", "Median compressed B/read"),
                                  ("decoded_bytes", "Median decoded B/read"), ("amplification", "Decoded/request"))
                    selection = [r | {"amplification": None if r["decoded_bytes"] is None else
                                      r["decoded_bytes"] / r["request"]} for r in selection]
                elif axis == "search":
                    row_fields = (("setup_ms", "Load / index, ms"), ("q1", "1 query, ms"), ("q10", "10 queries, ms"),
                                  ("q100", "100 queries, ms"), *fields)
                    if fm_enabled:
                        row_fields += (("build_ms", "Build, ms"), ("extract4k_ms", "Extract 4 KiB, ms"))
                        selection = [{"build_ms": None, "extract4k_ms": None} | r for r in selection]
                    selection = [r | {f"q{k}": v for k, v in r["queries_ms"].items()} for r in selection]
                headers = ["Codec", *(label for _, label in row_fields), "Stored bytes", "Pareto"]
                rows = []
                for row, pareto in zip(selection, rank(selection, fields), strict=True):
                    codec = "zstd-seekable" if axis == "region" and row["codec"] == "zstd" else row["codec"]
                    keys = [codec, *(row[key] if row[key] is not None else "" for key, _ in row_fields),
                            row["bytes"], int(pareto)]
                    display = [codec, *(f"{row[key]:.3f}" if row[key] is not None else "n/a" for key, _ in row_fields),
                               f"{row['bytes']:,}", "Yes" if pareto else ""]
                    rows.append((display, keys))
                md.extend([f"### {label}", markdown_table(headers, [display for display, _ in rows])])
                page.extend([f"<h3>{html.escape(label)}</h3>", html_table(headers, rows)])
    if parallel:
        verification = []
        for receipt in receipts:
            p = receipt["axes"]["parallel"]
            for workers in ("1", "2", "4"):
                audit = p["ace_audit"][workers]
                cpu = audit["worker_cpu_ns"]
                verification.append([receipt["runner"], workers, p["ace_blocks"], p["ace_block_bytes"] // 1024,
                                     len(cpu), ", ".join(f"{ns / 1e6:.3f}" for ns in cpu),
                                     f"{audit['process_cpu_ms'] / audit['wall_ms']:.2f}",
                                     f"{audit['decode_mb_s']:.1f}", f"{statistics.median(p['copy_mb_s'][workers]):.1f}"])
        table("ACEAPEX worker audit and RAM-copy ceiling",
              ("Runner", "Budget", "Blocks", "Block KiB", "Threads with CPU time", "Thread CPU sample, ms",
               "Process CPU / wall", "Audit-only D MB/s", "RAM copy MB/s"), verification)
    table("Pinned competitors", ("Tool", "Version or commit"), VERSIONS + (PARALLEL_VERSIONS if parallel else ())
          + ((FM_VERSION,) if fm_enabled else ()))
    table("Runner receipts", ("Runner", "OS / architecture", "vCPUs", "24 MiB fixture SHA-256", "chr22 text SHA-256"),
          [(r["runner"], r["platform"], r["cpus"], r["input_sha256"], r["axes"]["search"]["input_sha256"]) for r in receipts])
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
    if len({r["axes"]["search"]["input_sha256"] for r in receipts}) != 1:
        raise ValueError("Inconsistent chr22 input")
    expected_axes = set(AXES)
    if os.environ.get("COMPRESSED_ACCESS_PARALLEL") != "true":
        expected_axes.remove("parallel")
    if os.environ.get("COMPRESSED_ACCESS_REGION") != "true":
        expected_axes.remove("region")
    for receipt in receipts:
        if receipt["mode"] != "time" or set(receipt["axes"]) != expected_axes:
            raise ValueError("Receipt axes differ from the enabled benchmark axes")
        fm = [r for r in receipt["axes"]["search"]["rows"] if r["codec"] == "SDSL FM-index"]
        if os.environ.get("COMPRESSED_ACCESS_FM") == "true":
            if len(fm) != 1 or len(fm[0]["extract_samples_ms"]) != 15 or not fm[0]["bytes"] > 0:
                raise ValueError("FM-index search receipt is incomplete")
        elif fm:
            raise ValueError("FM-index receipt provided with its workflow flag disabled")
        for axis in receipt["axes"].values():
            gap = axis["aa"][-1]["gap"]
            if not 0 <= gap <= 0.05 or axis["accepted"] != (axis["effect"] >= 0.15 and axis["effect"] > gap):
                raise ValueError("A/A or screen receipt failed validation")
        if "region" in receipt["axes"]:
            region = receipt["axes"]["region"]
            grid = {4096, 16384, 65536}
            codecs = {"aceapex", "zstd", "bgzf", "rapidgzip"}
            pairs = [(row["g"], row["codec"]) for row in region["rows"]]
            if len(pairs) != 12 or set(pairs) != {(g, c) for g in grid for c in codecs} or any(
                row["request"] != 4096 or len(row["work"]) != 256 or any(
                    len(pair) != 2 or any(not isinstance(n, int) or n < 0 for n in pair) for pair in row["work"]
                ) or row["archive_bytes"] != statistics.median(pair[0] for pair in row["work"])
                or row["decoded_bytes"] != statistics.median(pair[1] for pair in row["work"])
                for row in region["rows"]
            ):
                raise ValueError("Region receipt lacks the matched 4/16/64 KiB grid")
            cells = region["cells"]
            if len(cells) != 3 or {cell["g"] for cell in cells} != grid or any(
                not 0 <= cell["aa"][-1]["gap"] <= 0.05 or len(cell["offsets"]) != 256 for cell in cells
            ) or any(cell["offsets"] != cells[0]["offsets"] for cell in cells[1:]):
                raise ValueError("Region receipt lacks shared offsets or a passing A/A")
    md, page = render(receipts)
    args.output.mkdir()
    (args.output / "TABLE.md").write_text(md, encoding="utf-8")
    (args.output / "index.html").write_text(SHELL + page + SORT, encoding="utf-8")
    (args.output / "results.json").write_text(json.dumps(receipts, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
