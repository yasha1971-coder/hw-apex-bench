#!/usr/bin/env python3
"""Independent HW-BLIZZ-1 receipt validation and rendering; no timing here."""
import argparse
import csv
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
import re
from statistics import median

MIB = 1 << 20
WARM_NS = 250_000_000
SHORT_NS = 20_000_000
CONTROL_NS = 100_000_000
AA_LIMIT = Fraction(3, 100)
CODECS = ("lz4", "blosclz", "zstd")
MODES = ("blizz", *(f"{c}:auto:shuffle" for c in CODECS),
         *(f"{c}:256k:{f}" for c in CODECS for f in ("shuffle", "delta")))
LEVELS = (1, 5, 9)
LAYOUTS = ("none", "shuffle", "bitshuffle")
REPRESENTATIONS = ("extended_lz", "palette", "sparse", "planes", "separated", "nf12")
SPECIALS = ("memcpy_blocks", "chunk_special_blocks", "run_special_blocks", "raw_blocks", "encoded_blocks")
TERRAIN_SHA = "cf790a87057dfdf126f9b314d9ec71d407afdedbe71c79e2b14c903d024ce0b9"
ANCHORS = {
    "seed0-1MiB-u16": "47f9064d6b70d65fff3d924a71a80ffa06f275443620beda741f184955acc403",
    "seed0-16MiB-u16": "61593e398fc27137ad989b77ff435eadc9d6f9496faf24c5e2e12c138c21d5da",
    "terrain-4MiB-i16-old": "b891286f6f6de94b873d3140290356295344fd899447092cd8a65abab29ca65b",
}
FOCAL = "seed0-1MiB-u16"
AA_INPUTS = (FOCAL, "seed0-16MiB-u16")
NEGATIVE = ("lz4:1k:shuffle", "lz4:256k:shuffle")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def integer(value, minimum=0):
    return type(value) is int and value >= minimum


def digest(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def input_manifest(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    require(data["numpy"] == "1.26.4" and data["source_terrain_sha256"] == TERRAIN_SHA,
            "source input identity differs")
    mn, mx = data["terrain_window_min"], data["terrain_window_max"]
    require(integer(mn) and integer(mx) and mn <= mx <= 65535, "terrain cast unsafe")
    entries = data["inputs"]
    expected = {f"{dataset}-{mib}MiB-{dtype}": (dtype, size, mib*MIB)
                for dataset in ("seed0", "terrain") for mib in (1, 16)
                for dtype, size in (("u16", 2), ("f32", 4), ("f64", 8))}
    expected["terrain-4MiB-i16-old"] = ("i16", 2, 4*MIB)
    observed = {}
    for row in entries:
        key = row["id"]
        require(key in expected and key not in observed, f"unexpected or duplicate input {key}")
        require((row["dtype"], row["typesize"], row["bytes"]) == expected[key] and
                row["file"] == key + ".bin" and digest(row["sha256"]) and row["source"],
                f"invalid input passport {key}")
        require(row["historical_anchor"] is (key in ANCHORS), f"wrong anchor label {key}")
        if key in ANCHORS:
            require(row["sha256"] == ANCHORS[key], f"historical anchor changed: {key}")
        observed[key] = row
    require(set(observed) == set(expected), "incomplete input inventory")
    return observed


def read_attempts(path, inputs):
    rows = []
    for line_number, text in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        row = json.loads(text)
        context = f"raw.jsonl:{line_number}"
        phase = row["phase"]
        require(phase in ("aa", "negative", "grid", "verify") and row["input_id"] in inputs and
                row["clevel"] in LEVELS and integer(row["group"]) and integer(row["attempt"], 1) and
                row["status"] in ("CLEAN", "LOADED", "WAIT", "ERROR"), f"{context}: invalid envelope")
        modes = row["modes"]
        require(isinstance(modes, list) and all(isinstance(mode, str) for mode in modes), f"{context}: invalid modes")
        if phase == "aa":
            require(row["input_id"] in AA_INPUTS and row["clevel"] == 5 and
                    len(modes) == 2 and modes[0] == modes[1] and modes[0] in MODES, f"{context}: invalid A/A key")
        elif phase == "negative":
            require(row["input_id"] == FOCAL and row["clevel"] == 5 and Counter(modes) == Counter(NEGATIVE),
                    f"{context}: invalid negative key")
        elif phase == "grid":
            require(row["group"] == 0 and Counter(modes) == Counter(MODES), f"{context}: invalid grid key")
        else:
            require(bool(modes) and set(modes) <= set(MODES) | set(NEGATIVE), f"{context}: invalid verification modes")
        if row["status"] in ("CLEAN", "LOADED") and phase != "verify":
            edges = (row["start"], row["end"])
            require(all(isinstance(edge, dict) and isinstance(edge["load1"], (int, float)) and
                        0 <= edge["load1"] < float("inf") and integer(edge["nproc"], 1) and edge["utc"]
                        for edge in edges), f"{context}: invalid timing boundaries")
            clean = all(edge["load1"] <= 1.0 for edge in edges)
            require(clean == (row["status"] == "CLEAN"), f"{context}: inconsistent load gate")
        if row["status"] == "CLEAN":
            require(row["error"] is None and isinstance(row["bench"], dict), f"{context}: missing clean bench")
        elif row["status"] == "WAIT":
            require(row["bench"] is None, f"{context}: WAIT contains a timed result")
        row["source_line"] = line_number
        rows.append(row)
    return rows


def check_tags(info, n, block):
    require(isinstance(info, dict), "Blizz tags missing")
    blocks = (n + block - 1) // block
    require(info["blocks"] == blocks and all(integer(info[name]) for name in SPECIALS) and
            sum(info[name] for name in SPECIALS) == blocks, "Blizz block accounting differs")
    require(integer(info["chunk_special_type"]) and info["chunk_special_type"] <= 4 and
            bool(info["chunk_special_type"]) == bool(info["chunk_special_blocks"]), "Blizz chunk special mismatch")
    require(info["memcpy_blocks"] in (0, blocks) and info["chunk_special_blocks"] in (0, blocks),
            "partial whole-chunk special accounting")
    layouts, representations = info["layouts"], info["modes"]
    require(set(layouts) == set(LAYOUTS) and set(representations) == set(REPRESENTATIONS) and
            all(integer(value) for value in (*layouts.values(), *representations.values())), "invalid Blizz tag counts")
    require(sum(representations.values()) == info["encoded_blocks"] and
            sum(layouts.values()) == info["encoded_blocks"] - representations["nf12"] and
            integer(info["bytedelta"]) and info["bytedelta"] <= sum(layouts.values()), "invalid Blizz representation totals")


def check_bench(row, item):
    bench = row["bench"]
    verify_only = row["phase"] == "verify"
    batch = CONTROL_NS if row["phase"] in ("aa", "negative") else SHORT_NS
    n = item["bytes"]
    require((bench["input_bytes"], bench["typesize"], bench["clevel"], bench["threads"], bench["verify_only"]) ==
            (n, item["typesize"], row["clevel"], 1, verify_only), "bench envelope differs")
    require(bench["warm_min_ns"] >= WARM_NS and (bench["batch_min_ns"] >= batch if verify_only else bench["batch_min_ns"] == batch) and len(bench["lanes"]) == len(row["modes"]),
            "bench timing thresholds or lanes differ")
    result = []
    for index, (mode, lane) in enumerate(zip(row["modes"], bench["lanes"], strict=True)):
        require(lane["mode"] == mode and lane["index"] == index and lane["byte_equal"] is True and
                lane["deterministic"] is True, f"oracle, mode or lane index differs for {mode}")
        stored, block = lane["stored_bytes"], lane["actual_block"]
        requested = 0 if mode == "blizz" or ":auto:" in mode else 1024 if ":1k:" in mode else 256*1024
        require(integer(stored, 16) and stored <= n+64 and integer(block, 1) and block <= n and
                lane["block_requested"] == requested, f"invalid chunk metadata for {mode}")
        ratio = Fraction(n, stored)
        require(abs(float(ratio) - lane["ratio"]) <= 1e-10 * float(ratio), f"ratio differs for {mode}")
        if mode == "blizz":
            check_tags(lane["blizz"], n, block)
        else:
            require(lane["blizz"] is None, "conventional lane has Blizz tags")
        value = {"mode": mode, "stored_bytes": stored, "requested_block_bytes": requested,
                 "actual_block_bytes": block, "ratio": ratio, "blizz": lane["blizz"],
                 "source_line": row["source_line"]}
        if verify_only:
            require(not lane["rounds"], "untimed verification has timed rounds")
        else:
            require(len(lane["warm_ns"]) == len(lane["warm_calls"]) == 2 and
                    all(integer(ns, WARM_NS) for ns in lane["warm_ns"]) and
                    all(integer(calls, 1) for calls in lane["warm_calls"]), "warm-up receipt invalid")
            rounds = lane["rounds"]
            require(len(rounds) == 5 and all(len(sample) == 4 and all(integer(sample[i], batch) for i in (0, 2)) and
                    all(integer(sample[i], 1) for i in (1, 3)) for sample in rounds), "invalid round samples")
            value["compression_MB_s"], value["decompression_MB_s"] = (
                median(Fraction(n * sample[i+1] * 1000, sample[i]) for sample in rounds) for i in (0, 2))
        result.append(value)
    return result


def symmetric_gap(left, right):
    return 2 * abs(left-right)/(left+right)


def gates(rows, checked):
    aa_groups = sorted({row["group"] for row in rows if row["phase"] == "aa"})
    expected = {(input_id, mode) for input_id in AA_INPUTS for mode in MODES}
    group_results = []
    for group in aa_groups:
        clean = [row for row in rows if row["phase"] == "aa" and row["group"] == group and row["status"] == "CLEAN"]
        keys = [(row["input_id"], row["modes"][0]) for row in clean]
        require(len(keys) == len(set(keys)), f"duplicate clean A/A cell in group {group}")
        checks = []
        for row in clean:
            left, right = checked[row["source_line"]]
            require((left["stored_bytes"], left["actual_block_bytes"], left["blizz"]) ==
                    (right["stored_bytes"], right["actual_block_bytes"], right["blizz"]), "A/A archive metadata differs")
            cg, dg = (symmetric_gap(left[key], right[key]) for key in ("compression_MB_s", "decompression_MB_s"))
            checks.append({"input_id": row["input_id"], "mode": left["mode"], "source_line": row["source_line"],
                           "C_gap_percent": float(cg*100), "D_gap_percent": float(dg*100),
                           "pass": cg <= AA_LIMIT and dg <= AA_LIMIT})
        group_results.append({"group": group, "clean": len(clean), "expected": len(expected),
                              "pass": set(keys) == expected and all(x["pass"] for x in checks), "checks": checks,
                              "last_clean_line": max((row["source_line"] for row in clean), default=None)})
    latest = group_results[-1] if group_results else None
    aa_pass = bool(latest and latest["pass"])
    negatives = [row for row in rows if row["phase"] == "negative" and row["status"] == "CLEAN"]
    require(len(negatives) <= 1, "duplicate clean negative control")
    negative = {"pass": False, "clean": len(negatives)}
    if negatives:
        record = negatives[0]
        lanes = {lane["mode"]: lane for lane in checked[record["source_line"]]}
        tiny, fixed = (lanes[mode] for mode in NEGATIVE)
        ratio = tiny["decompression_MB_s"] / fixed["decompression_MB_s"]
        negative.update({"pass": tiny["actual_block_bytes"] == 1024 and fixed["actual_block_bytes"] == 256*1024 and ratio <= Fraction(9,10),
                         "source_line": record["source_line"], "tiny_actual_block_bytes": tiny["actual_block_bytes"],
                         "fixed_actual_block_bytes": fixed["actual_block_bytes"],
                         "tiny_D_MB_s": float(tiny["decompression_MB_s"]), "fixed_D_MB_s": float(fixed["decompression_MB_s"]),
                         "D_ratio": float(ratio)})
    clean_grid = [row for row in rows if row["phase"] == "grid" and row["status"] == "CLEAN"]
    key_list = [(row["input_id"], row["clevel"]) for row in clean_grid]
    require(len(key_list) == len(set(key_list)), "duplicate clean grid cell")
    chronology = not clean_grid or (aa_pass and negative["pass"] and
                  latest["last_clean_line"] < negative["source_line"] < min(row["source_line"] for row in clean_grid))
    return {"A_A_pass": aa_pass, "A_A_groups": group_results, "negative": negative,
            "chronology_pass": chronology, "grid_clean": len(clean_grid), "grid_expected": 39,
            "status_counts": dict(Counter(row["status"] for row in rows)),
            "phase_status_counts": {phase: dict(Counter(row["status"] for row in rows if row["phase"] == phase))
                                    for phase in ("aa", "negative", "grid", "verify")},
            "publish": aa_pass and negative["pass"] and chronology and len(clean_grid) == 39}


def field_names():
    return ("input_id", "dtype", "typesize", "input_bytes", "input_sha256", "historical_anchor", "clevel", "mode",
            "requested_block_bytes", "actual_block_bytes", "stored_bytes", "ratio", "compression_MB_s", "decompression_MB_s",
            "byte_equal", "deterministic", "source_line", "blocks", *SPECIALS, "chunk_special_type",
            *("layout_"+key for key in LAYOUTS), "bytedelta", *("representation_"+key for key in REPRESENTATIONS))


def decimal(value, digits=6):
    return f"{float(value):.{digits}f}"


def write_csv(path, grid, inputs):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=field_names(), lineterminator="\n")
        writer.writeheader()
        for input_id, item in inputs.items():
            for level in LEVELS:
                for mode in MODES:
                    lane = grid[input_id, level, mode]
                    out = {"input_id": input_id, "dtype": item["dtype"], "typesize": item["typesize"],
                           "input_bytes": item["bytes"], "input_sha256": item["sha256"], "historical_anchor": item["historical_anchor"],
                           "clevel": level, "mode": mode, "byte_equal": True, "deterministic": True,
                           **{key: lane[key] for key in ("requested_block_bytes", "actual_block_bytes", "stored_bytes", "source_line")},
                           **{key: decimal(lane[key], 9) for key in ("ratio", "compression_MB_s", "decompression_MB_s")}}
                    info = lane["blizz"]
                    if info is not None:
                        out.update({key: info[key] for key in ("blocks", *SPECIALS, "chunk_special_type", "bytedelta")})
                        out.update({"layout_"+key: info["layouts"][key] for key in LAYOUTS})
                        out.update({"representation_"+key: info["modes"][key] for key in REPRESENTATIONS})
                    writer.writerow(out)


def mdrow(*fields):
    return "| " + " | ".join(map(str, fields)) + " |"


def cell(lane):
    raw = lane["stored_bytes"]
    ratio, c, d = (decimal(lane[key], digits) for key, digits in (("ratio", 3), ("compression_MB_s", 1), ("decompression_MB_s", 1)))
    return f"[{raw:,} / {ratio} / {c} / {d} / {lane['actual_block_bytes']/1024:g}](raw.jsonl#L{lane['source_line']})"


def result_md(grid, inputs, checks):
    blizz, auto, fixed, actual_default = (grid[FOCAL, 5, mode] for mode in
        ("blizz", "lz4:auto:shuffle", "lz4:256k:shuffle", "blosclz:auto:shuffle"))
    auto_d = blizz["decompression_MB_s"] / auto["decompression_MB_s"]
    fixed_d = blizz["decompression_MB_s"] / fixed["decompression_MB_s"]
    fixed_size = Fraction(blizz["stored_bytes"], fixed["stored_bytes"])
    default_d = blizz["decompression_MB_s"] / actual_default["decompression_MB_s"]
    points = [v for k, v in grid.items() if k[2] == "blizz"]
    sized = [grid[key, level, "blizz"] for key, item in inputs.items() if item["bytes"] in (MIB, 16*MIB) for level in LEVELS]
    block_pass_count = sum(lane["actual_block_bytes"] == 128*1024 for lane in sized)
    observed_modes = {mode for lane in points for mode, count in lane["blizz"]["modes"].items() if count}
    focal_tags = blizz["blizz"]
    group = checks["A_A_groups"][-1]
    cgap = max(point["C_gap_percent"] for point in group["checks"])
    dgap = max(point["D_gap_percent"] for point in group["checks"])
    negative = checks["negative"]
    two_byte = [(key, level) for key, item in inputs.items() if item["typesize"] == 2 for level in LEVELS]
    shuffle_d = [grid[key, level, "blizz"]["decompression_MB_s"] / grid[key, level, "lz4:256k:shuffle"]["decompression_MB_s"]
                 for key, level in two_byte]
    delta_d = [grid[key, level, "blizz"]["decompression_MB_s"] / grid[key, level, "lz4:256k:delta"]["decompression_MB_s"]
               for key, level in two_byte]
    shuffle_size = [grid[key, level, "blizz"]["stored_bytes"] < grid[key, level, "lz4:256k:shuffle"]["stored_bytes"]
                    for key, level in two_byte]
    lines = ["# BLOSC-814-4 — Blizz in C-Blosc2 v3.10.0", "",
             "C-Blosc2 v3.10.0, `b04e42ed53e432a4cb0834dbb12cd939b030f3f2`, unchanged upstream source. AMD EPYC 4344P, ACE-core, CPU0 pinned, one thread. All sizes include the complete chunk. The three historical byte-identical anchors and ten newly derived inputs are identified below.", "",
             f"On the original synthetic 1 MiB u16 input at clevel 5, Blizz used a {blizz['actual_block_bytes']/1024:g} KiB outer block. Its median D was {decimal(blizz['decompression_MB_s'],1)} MB/s ({decimal(auto_d,3)}× conventional LZ4 auto-shuffle and {decimal(fixed_d,3)}× LZ4 fixed 256 KiB shuffle) at {blizz['stored_bytes']:,} bytes ({decimal(fixed_size,4)}× the latter's size). The actual conventional library default, BloscLZ auto-shuffle at clevel 5, gave {decimal(actual_default['decompression_MB_s'],1)} MB/s (Blizz/default D = {decimal(default_d,3)}×).", "",
             f"Its actual internal tags: layouts {focal_tags['layouts']}, ByteDelta on {focal_tags['bytedelta']} blocks, encoded modes {focal_tags['modes']}, raw {focal_tags['raw_blocks']} and run-special {focal_tags['run_special_blocks']}. See the complete inventory below.", "",
             "[Full 390-row CSV](results.csv) · [Raw attempts](raw.jsonl) · [Inputs and SHA-256](inputs.json) · [Build and measurement passport](passport.json) · [Gates](gates.json) · [Preregistration](CALIBRATION.md)", "",
             "## What Blizz selects", "",
             "The v3.10.0 [Blizz guide](https://github.com/Blosc/c-blosc2/blob/v3.10.0/bench/blizz.md) and [official benchmark](https://github.com/Blosc/c-blosc2/blob/v3.10.0/bench/bench_blizz.c) describe per-block layout and representation tags. With blocksize 0 the outer block follows [STUNE](https://github.com/Blosc/c-blosc2/blob/v3.10.0/blosc/stune.c); this is its default rule rather than a timed search over candidate block sizes. The tables record the chunk's actual header block size, internal layouts, ByteDelta flag, representation and raw/special blocks separately. NF12 carries no layout count.", "",
             f"Across all {len(two_byte)} two-byte input/level combinations, Blizz stored fewer bytes than LZ4 fixed 256 KiB shuffle in {sum(shuffle_size)}/{len(two_byte)}, and reached at least 90% of its D in {sum(x >= Fraction(9,10) for x in shuffle_d)}/{len(two_byte)} (D ratios {decimal(min(shuffle_d),3)}–{decimal(max(shuffle_d),3)}). Relative to fixed 256 KiB shuffle+ByteDelta, it reached that D threshold in {sum(x >= Fraction(9,10) for x in delta_d)}/{len(two_byte)} (ratios {decimal(min(delta_d),3)}–{decimal(max(delta_d),3)}). These settings have different stored sizes, reported together below.", "",
             "## Primary exact-input comparison", "",
             "| Codec / filter / block request | Actual block KiB | Stored bytes | Ratio | C MB/s | D MB/s |",
             "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for mode in MODES:
        lane = grid[FOCAL, 5, mode]
        lines.append(mdrow(mode, f"{lane['actual_block_bytes']/1024:g}", lane["stored_bytes"], decimal(lane["ratio"], 3),
                           decimal(lane["compression_MB_s"],1), decimal(lane["decompression_MB_s"],1)))
    lines += ["", "## Predictions versus measured values", "",
              "Primary gate values use the exact fractional rate and exact integer chunk size. Display values are rounded after the decisions.", "",
              "| Forecast | Coordinator / HW probability | Measured | Verdict |", "| --- | --- | --- | --- |",
              mdrow("Focal Blizz D ≥ LZ4 auto", "75% / 55%", decimal(auto_d,6)+"×", "HIT" if auto_d >= 1 else "MISS"),
              mdrow("Focal Blizz D ≥ 0.9 × LZ4 256 KiB shuffle", "50% / 30%", decimal(fixed_d,6)+"×", "HIT" if fixed_d >= Fraction(9,10) else "MISS"),
              mdrow("Focal Blizz bytes ≤ LZ4 256 KiB shuffle", "60% / 70%", f"{blizz['stored_bytes']:,} / {fixed['stored_bytes']:,}", "HIT" if fixed_size <= 1 else "MISS"),
              mdrow("Blizz outer block 128 KiB for 1 and 16 MiB", "— / 95%", f"{block_pass_count}/{len(sized)}", "HIT" if block_pass_count == len(sized) else "MISS"),
              mdrow("More than one encoded internal representation across grid", "— / 80%", ", ".join(sorted(observed_modes)) or "none", "HIT" if len(observed_modes)>1 else "MISS"),
              mdrow("Negative: actual 1 KiB LZ4 D ≤ 0.90 × 256 KiB", "— / 90%", f"{negative['D_ratio']:.6f}×", "HIT"), "",
              "## Gates and interpretation", "",
              f"A/A group {group['group']} passed all {group['clean']} independent duplicate cells (40 C/D comparisons); maximum symmetric spread C {cgap:.4f}%, D {dgap:.4f}%, threshold ≤3%. All recorded groups remain in the receipts. Negative control actual blocks {negative['tiny_actual_block_bytes']/1024:g} and {negative['fixed_actual_block_bytes']/1024:g} KiB: D {negative['tiny_D_MB_s']:.1f} and {negative['fixed_D_MB_s']:.1f} MB/s, ratio {negative['D_ratio']:.4f}. All 390 accepted grid lanes demonstrated deterministic compressed chunks and byte-exact round trips; benchmark validates lanes and each timed batch outside its timed interval. Five median rates per direction, at least 250 ms warm-up and 20 ms per observation (100 ms for controls).", "",
              "Raw attempt totals: " + ", ".join(f"{key}={value}" for key,value in sorted(checks["status_counts"].items())) + ". Loaded attempts are retained and excluded.", "",
              "The previous published last answer used seed-0 u16 1 MiB and terrain i16 4 MiB; the seed-0 u16 16 MiB buffer was also published earlier. The float32/64 casts and new terrain prefixes at 1/16 MiB are newly derived data from the same source. Their results describe only these derived bytes and this host. Historical and newly derived input identities are kept separate.", "",
              "## Complete comparison", "",
              "For the previous fastest-D 256 KiB filter on exact synthetic u16, choose shuffle for LZ4/BloscLZ at all three levels and for Zstd at clevel 1; choose shuffle+ByteDelta for Zstd at 5/9. On the exact 4 MiB terrain anchor the previous fastest-D filter was shuffle for all three codecs and levels. Both manual variants are measured here for every input; selection on newly derived types has no historical baseline.", "",
              "Each cell gives stored bytes / compression ratio (raw ÷ stored) / C MB/s / D MB/s / actual block KiB, linked to the exact source receipt. `fixed` requests 256 KiB; the last column uses shuffle+ByteDelta. Blizz has no outer filters. The library default is represented by BloscLZ clevel 5 auto-shuffle. The 39 Blizz points appear in each codec table for direct comparison; the CSV has exactly 390 unique points.", ""]
    for codec in CODECS:
        lines += [f"### {codec}", "", "| Input | L | Blizz auto | Conventional auto shuffle | Fixed shuffle | Fixed shuffle+ByteDelta |",
                  "| --- | ---: | --- | --- | --- | --- |"]
        for key in inputs:
            for level in LEVELS:
                lanes = (grid[key, level, mode] for mode in ("blizz",f"{codec}:auto:shuffle",f"{codec}:256k:shuffle",f"{codec}:256k:delta"))
                lines.append(mdrow(key,level,*(cell(lane) for lane in lanes)))
        lines.append("")
    lines += ["## Blizz internal block inventory", "",
              "N = no layout, S = shuffle, B = bitshuffle; ByteDelta is an overlapping flag. The representation columns count encoded blocks only. The raw and special columns separate Blosc memcpy chunks, whole-chunk special types, run-special blocks and uncompressed block payloads.", "",
              "| Input | L | Actual block KiB | Total | Memcpy | Chunk special (type) | Run special | Raw | Encoded | N/S/B | Delta | Extended LZ | Palette | Sparse | Planes | Separated | NF12 |",
              "| --- | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for key in inputs:
        for level in LEVELS:
            lane = grid[key,level,"blizz"]
            b = lane["blizz"]
            lines.append(mdrow(key,level,f"{lane['actual_block_bytes']/1024:g}",b["blocks"],b["memcpy_blocks"],
                f"{b['chunk_special_blocks']} ({b['chunk_special_type']})",b["run_special_blocks"],b["raw_blocks"],b["encoded_blocks"],
                "/".join(str(b["layouts"][x]) for x in LAYOUTS),b["bytedelta"],*(b["modes"][x] for x in REPRESENTATIONS)))
    lines += ["", "## Input identities", "", "| Input | Bytes | Historical anchor | SHA-256 |", "| --- | ---: | --- | --- |"]
    for key,item in inputs.items():
        lines.append(mdrow(key,item["bytes"],"yes" if item["historical_anchor"] else "new derivation",f"`{item['sha256']}`"))
    lines += ["", "See [inputs.json](inputs.json) for exact generated file names, dtypes and terrain crop descriptions. See [passport.json](passport.json) for source/binary/compiler identity and the precise measurement command. No upstream source changes were made.", ""]
    return "\n".join(lines)


def reduce(run, output):
    inputs = input_manifest(run/"inputs.json")
    rows = read_attempts(run/"raw.jsonl", inputs)
    checked = {r["source_line"]: check_bench(r, inputs[r["input_id"]]) for r in rows if r["status"] == "CLEAN"}
    check = gates(rows, checked)
    output.mkdir(parents=True, exist_ok=True)
    (output/"gates.json").write_text(json.dumps(check, indent=2, allow_nan=False)+"\n", encoding="utf-8", newline="\n")
    if not check["publish"]:
        print(json.dumps({key: check[key] for key in ("A_A_pass","negative","chronology_pass","grid_clean","publish")},allow_nan=False))
        return 2
    grid = {(row["input_id"], row["clevel"], lane["mode"]): lane for row in rows if row["phase"] == "grid" and row["status"] == "CLEAN"
            for lane in checked[row["source_line"]]}
    require(set(grid) == {(key, level, mode) for key in inputs for level in LEVELS for mode in MODES}, "wrong main inventory")
    write_csv(output/"results.csv", grid, inputs)
    (output/"RESULTS.md").write_text(result_md(grid, inputs, check), encoding="utf-8", newline="\n")
    print("PASS: A/A, negative, chronology; complete 390-point grid")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    raise SystemExit(reduce(args.run, args.output))
