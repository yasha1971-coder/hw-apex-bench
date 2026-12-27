#!/usr/bin/env python3
"""Summarize admitted, single-level receipts without discarding observations."""
import argparse
import json
import statistics
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("logs", nargs="+", type=Path)
args = parser.parse_args()
for path in args.logs:
    observations = {}
    inventories = []
    verified = []
    versions = []
    for line in path.read_text().splitlines():
        cols = line.split("\t")
        if cols[0] == "OBS":
            _, level, round_id, lane, sweeps, ns, decoded_bytes, warm_sweeps, warm_ns = cols
            sample = dict(level=int(level), round=int(round_id), lane=lane,
                          sweeps=int(sweeps), ns=int(ns), bytes=int(decoded_bytes),
                          warm_sweeps=int(warm_sweeps), warm_ns=int(warm_ns))
            assert sample["ns"] >= 1_000_000_000
            assert sample["warm_ns"] >= 250_000_000
            sample["MBps"] = sample["bytes"] * 1000 / sample["ns"]
            observations.setdefault(lane, []).append(sample)
        elif cols[0] == "INVENTORY":
            inventories.append(list(map(int, cols[1:])))
        elif cols[0] == "BYTE_EXACT":
            verified.append(list(map(int, cols[1:])))
        elif cols[0] == "ZSTD_VERSION":
            versions.append(cols[1])
    assert len(inventories) == len(verified) == len(versions) == 1
    level, stored, pages, dictionary, compressed, raw, _ = inventories[0]
    assert verified[0] == [level, pages]
    assert set(observations) == {"native0", "native1", "ruzstd0", "ruzstd1"}
    for samples in observations.values():
        assert sorted(s["round"] for s in samples) == list(range(5))
        assert all(s["level"] == level and s["bytes"] == s["sweeps"] * raw for s in samples)
    def summary(name):
        a = [s["MBps"] for s in sorted(observations[f"{name}0"], key=lambda s: s["round"])]
        b = [s["MBps"] for s in sorted(observations[f"{name}1"], key=lambda s: s["round"])]
        med_a, med_b = statistics.median(a), statistics.median(b)
        aa = 200 * abs(med_a - med_b) / (med_a + med_b)
        pairs = [(x + y) / 2 for x, y in zip(a, b)]
        pair_diffs = [200 * abs(x - y) / (x + y) for x, y in zip(a, b)]
        return dict(median_MBps=statistics.median(pairs), A_A_pct=aa,
                    lane_medians=[med_a, med_b], pair_means=pairs,
                    max_pair_A_A_pct=max(pair_diffs), pass_A_A=aa <= 3.0)
    native, pure = summary("native"), summary("ruzstd")
    print(json.dumps(dict(path=str(path), level=level, compressed_file_bytes=stored,
                          pages=pages, dictionary_pages=dictionary, compressed_page_payload_bytes=compressed,
                          raw_page_payload_bytes=raw, native=native, ruzstd=pure,
                          native_over_ruzstd=native["median_MBps"] / pure["median_MBps"],
                          pass_all=native["pass_A_A"] and pure["pass_A_A"],
                          zstd_version=versions[0]), sort_keys=True))
