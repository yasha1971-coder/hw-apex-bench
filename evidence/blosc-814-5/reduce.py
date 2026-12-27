#!/usr/bin/env python3
"""Independent HW-BLIZZ-2 receipt validation and rendering; no timing here."""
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
MODES = {
    1: ("blizz", "blizz:256k"),
    2: ("blizz", "blizz:256k"),
    5: ("blizz", "blosclz:256k:shuffle", "lz4:256k:shuffle"),
}
LEVELS = (1, 2, 5)
BLIZZ = ("blizz", "blizz:256k")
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
TERRAIN = "terrain-4MiB-i16-old"
AA_INPUTS = (FOCAL, TERRAIN)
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
                for dtype, size in (("u16", 2),)}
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
            require(row["input_id"] in AA_INPUTS and
                    len(modes) == 2 and modes[0] == modes[1] and modes[0] in MODES[row["clevel"]], f"{context}: invalid A/A key")
        elif phase == "negative":
            require(row["input_id"] == FOCAL and row["clevel"] == 5 and Counter(modes) == Counter(NEGATIVE),
                    f"{context}: invalid negative key")
        elif phase == "grid":
            require(row["group"] == 0 and Counter(modes) == Counter(MODES[row["clevel"]]), f"{context}: invalid grid key")
        else:
            require(bool(modes) and set(modes) <= set(MODES[row["clevel"]]) | set(NEGATIVE), f"{context}: invalid verification modes")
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
            integer(info["bytedelta"]) and layouts["none"] == 0 and info["bytedelta"] <= layouts["shuffle"], "invalid 16-bit Blizz representation totals")
    # Stored ordinary tags retain the exact byte; four synthetic sentinels identify
    # blocks without an ordinary Blizz payload tag, as declared by the inspector.
    tags = info["block_tags"]
    require(len(tags) == blocks and all(integer(tag) and tag <= 255 for tag in tags), "wrong per-block tag inventory")
    counts = Counter(tags)
    for tag, key in zip((0x80,0x81,0x82,0x83), SPECIALS[:4]):
        require(counts.pop(tag,0) == info[key], "special/raw tag count differs")
    actual_layouts, actual_reps = Counter(), Counter()
    deltas = 0
    for tag, count in counts.items():
        mode, layout = tag >> 3, tag & 3
        require(mode <= 5, "unknown mode tag")
        actual_reps[REPRESENTATIONS[mode]] += count
        if mode == 5:
            require(tag == 40, "unexpected NF12 tag")
        else:
            require(layout in (1,2) and (not (tag & 4) or layout == 1), "invalid shuffle/ByteDelta tag")
            actual_layouts[LAYOUTS[layout]] += count
            deltas += count if tag & 4 else 0
    require(deltas == info["bytedelta"] and all(actual_layouts[k] == layouts[k] for k in LAYOUTS) and
            all(actual_reps[k] == representations[k] for k in REPRESENTATIONS), "per-block tags disagree with aggregate counts")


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
        if mode in BLIZZ:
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
    expected = {(input_id, clevel, mode) for input_id in AA_INPUTS for clevel in LEVELS for mode in MODES[clevel]}
    group_results = []
    for group in aa_groups:
        clean = [row for row in rows if row["phase"] == "aa" and row["group"] == group and row["status"] == "CLEAN"]
        keys = [(row["input_id"], row["clevel"], row["modes"][0]) for row in clean]
        require(len(keys) == len(set(keys)), f"duplicate clean A/A cell in group {group}")
        checks = []
        for row in clean:
            left, right = checked[row["source_line"]]
            require((left["stored_bytes"], left["actual_block_bytes"], left["blizz"]) ==
                    (right["stored_bytes"], right["actual_block_bytes"], right["blizz"]), "A/A archive metadata differs")
            cg, dg = (symmetric_gap(left[key], right[key]) for key in ("compression_MB_s", "decompression_MB_s"))
            checks.append({"input_id": row["input_id"], "clevel": row["clevel"], "mode": left["mode"], "source_line": row["source_line"],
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
            "chronology_pass": chronology, "grid_clean": len(clean_grid), "grid_expected": 15,
            "status_counts": dict(Counter(row["status"] for row in rows)),
            "phase_status_counts": {phase: dict(Counter(row["status"] for row in rows if row["phase"] == phase))
                                    for phase in ("aa", "negative", "grid", "verify")},
            "publish": aa_pass and negative["pass"] and chronology and len(clean_grid) == 15}


def field_names():
    return ("input_id", "dtype", "typesize", "input_bytes", "input_sha256", "historical_anchor", "clevel", "mode",
            "requested_block_bytes", "actual_block_bytes", "stored_bytes", "ratio", "compression_MB_s", "decompression_MB_s",
            "byte_equal", "deterministic", "source_line", "blocks", *SPECIALS, "chunk_special_type",
            *("layout_"+key for key in LAYOUTS), "bytedelta", *("representation_"+key for key in REPRESENTATIONS), "shuffle_only", "shuffle_bytedelta", "bitshuffle_only")


def decimal(value, digits=6):
    return f"{float(value):.{digits}f}"


def write_csv(path, grid, inputs):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=field_names(), lineterminator="\n")
        writer.writeheader()
        for input_id, item in inputs.items():
            for level in LEVELS:
                for mode in MODES[level]:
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
                        out.update({"shuffle_only": info["layouts"]["shuffle"]-info["bytedelta"],
                                    "shuffle_bytedelta": info["bytedelta"], "bitshuffle_only": info["layouts"]["bitshuffle"]})
                    writer.writerow(out)


def mdrow(*fields):
    return "| " + " | ".join(map(str, fields)) + " |"


def cell(lane):
    raw = lane["stored_bytes"]
    ratio, c, d = (decimal(lane[key], digits) for key, digits in (("ratio", 3), ("compression_MB_s", 1), ("decompression_MB_s", 1)))
    return f"[{raw:,} / {ratio} / {c} / {d} / {lane['actual_block_bytes']/1024:g}](raw.jsonl#L{lane['source_line']})"


def result_md(grid, inputs, checks):
    focal = grid[TERRAIN, 1, "blizz:256k"]
    lz4 = grid[TERRAIN, 5, "lz4:256k:shuffle"]
    blosclz = grid[TERRAIN, 5, "blosclz:256k:shuffle"]
    d_ratio = focal["decompression_MB_s"] / lz4["decompression_MB_s"]
    terrain_tags = [(level, mode, grid[TERRAIN, level, mode]["blizz"]) for level in (1, 2) for mode in MODES[level]]
    group = checks["A_A_groups"][-1]
    cgap = max(point["C_gap_percent"] for point in group["checks"])
    dgap = max(point["D_gap_percent"] for point in group["checks"])
    negative = checks["negative"]
    rows = ["# BLOSC-814-5 — Blizz levels 1 and 2, requested 256 KiB blocks", "",
            "Pinned unchanged C-Blosc2 v3.10.0, AMD EPYC 4344P, CPU0 pinned, one thread. All five 16-bit inputs reuse the exact bytes from BLOSC-814-4. Conventional comparators run at clevel 5 throughout, as requested. All sizes include the complete chunk; ratios are uncompressed bytes divided by complete chunk bytes.", "",
            "[Full CSV](results.csv) · [Raw receipts](raw.jsonl) · [Input identities](inputs.json) · [Measured passport](passport.json) · [Gates](gates.json) · [Independent block inventory](block-inventory.csv) · [Preregistration](CALIBRATION.md)", "",
            "## Original 4 MiB terrain tile", "",
            "| Mode | Level | Requested block bytes | Actual block KiB | Stored bytes | Ratio | C MB/s | D MB/s |", "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for lev in LEVELS:
        for mode in MODES[lev]:
            v=grid[TERRAIN,lev,mode]
            rows.append(mdrow(mode,lev,v["requested_block_bytes"],v["actual_block_bytes"]//1024,v["stored_bytes"],decimal(v["ratio"],3),decimal(v["compression_MB_s"],1),decimal(v["decompression_MB_s"],1)))
    rows += ["", "## Preregistered predictions", "", "All verdicts use exact unrounded rate fractions or integer sizes and block counts.", "",
             "| Forecast | Coordinator probability | HW probability | Measured | Verdict |", "| --- | ---: | ---: | --- | --- |",
             mdrow("Terrain Blizz L1/256 KiB D ≥ 0.9 × LZ4 L5/256 KiB shuffle", "55%", "40%", decimal(d_ratio,6)+"×", "HIT" if d_ratio >= Fraction(9,10) else "MISS"),
             mdrow("Terrain Blizz L1/256 KiB bytes < BloscLZ L5/256 KiB shuffle", "70%", "65%", f"{focal['stored_bytes']:,} / {blosclz['stored_bytes']:,}", "HIT" if focal["stored_bytes"] < blosclz["stored_bytes"] else "MISS")]
    for level, mode, tags in terrain_tags:
        rows.append(mdrow(f"Terrain L{level} {mode}: majority shuffle+ByteDelta of all actual blocks", "75%", "75%", f"{tags['bytedelta']}/{tags['blocks']}", "HIT" if 2*tags['bytedelta'] > tags['blocks'] else "MISS"))
    explicit = sum(grid[input_id, level, "blizz:256k"]["actual_block_bytes"] == 262144 for input_id in inputs for level in (1, 2))
    rows.append(mdrow("Explicit Blizz 256 KiB actual block on all inputs", "-", "95%", f"{explicit}/10", "HIT" if explicit == 10 else "MISS"))
    rows += ["", "## Complete comparison", "", "Each cell gives stored bytes / ratio / C MB/s / D MB/s / actual block KiB. Each links to its raw receipt.", "",
             "| Input | L1 auto | L1 256 KiB | L2 auto | L2 256 KiB | L5 auto | BloscLZ L5/256 KiB shuffle | LZ4 L5/256 KiB shuffle |", "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for input_id in inputs:
        rows.append(mdrow(input_id,*(cell(grid[input_id,lev,mode]) for lev in LEVELS for mode in MODES[lev])))
    rows += ["", "## Blizz internal block inventory", "", "Shuffle-only, shuffle+ByteDelta, bitshuffle and NF12 are exclusive encoded-block classes. Raw, run-special, whole-chunk special and memcpy are counted separately from encoded classes. The sum is the actual header block count. Raw receipts retain `block_tags` in block order; ordinary tags are exact stored bytes and 128/129/130/131 denote memcpy/whole-chunk special/run-special/raw respectively.", "",
             "| Input | Level | Mode | Actual block KiB | Total | Shuffle only | Shuffle+ByteDelta | Bitshuffle | NF12 | Raw | Run special | Chunk special (type) | Memcpy |", "| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | ---: |"]
    for input_id in inputs:
        for lev in LEVELS:
            for mode in MODES[lev]:
                v=grid[input_id,lev,mode]
                if mode not in BLIZZ:
                    continue
                t=v["blizz"]
                rows.append(mdrow(input_id,lev,mode,v["actual_block_bytes"]//1024,t["blocks"],t["layouts"]["shuffle"]-t["bytedelta"],t["bytedelta"],t["layouts"]["bitshuffle"],t["modes"]["nf12"],t["raw_blocks"],t["run_special_blocks"],f"{t['chunk_special_blocks']} ({t['chunk_special_type']})",t["memcpy_blocks"]))
    rows += ["", "## Controls", "",
             f"A/A group {group['group']}: {group['clean']}/{group['expected']} independent duplicate cells, {2*group['clean']} directional comparisons, maximum C {cgap:.4f}%, D {dgap:.4f}% (limit 3%). Negative control actual blocks {negative['tiny_actual_block_bytes']//1024} and {negative['fixed_actual_block_bytes']//1024} KiB; D ratio {negative['D_ratio']:.4f}. 35 unique grid rows, byte-exact and deterministic. Five median rates per direction, at least 250 ms warmup, 20 ms per observation (100 ms for controls).", "",
             "Attempt totals: " + ", ".join(f"{key}={value}" for key,value in sorted(checks["status_counts"].items())) + ". LOADED and WAIT attempts retained; only CLEAN cells supply results.", ""]
    return "\n".join(rows)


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
    require(set(grid) == {(key, level, mode) for key in inputs for level in LEVELS for mode in MODES[level]}, "wrong main inventory")
    write_csv(output/"results.csv", grid, inputs)
    (output/"RESULTS.md").write_text(result_md(grid, inputs, check), encoding="utf-8", newline="\n")
    print("PASS: A/A, negative, chronology; complete 35-point grid")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    raise SystemExit(reduce(args.run, args.output))
