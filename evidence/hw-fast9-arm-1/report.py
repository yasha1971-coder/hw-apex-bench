#!/usr/bin/env python3
"""Validate ARM timing receipts and compare the two codec ladders."""
import argparse
import csv
import json
import math
from pathlib import Path
import re


GRID = {'aceapex 1', 'aceapex 3', 'aceapex 9', 'misa77 3', 'misa77 5', 'misa77 6'}
AA = {'aceapex 9', 'misa77 3'}
N = 211_947_520


def load(path, expected, size):
    for name in ('stdout.txt', 'stderr.txt'):
        if re.search(r'\bmismatch\b|\b(?:compression|decompression) error\b',
                     (path / name).read_text(errors='replace'), re.I):
            raise ValueError(f'round-trip failure in {path / name}')
    rows = {}
    with (path / 'silesia.tar.tbb').open(newline='') as stream:
        for entry in csv.DictReader(stream, delimiter='\t'):
            name = entry['codec'] + ' ' + entry['level']
            stored = int(entry['csize'])
            dtime = float(entry['dtime'])
            if (entry['dataset'] != 'silesia.tar' or int(entry['size']) != size or name in rows
                    or entry['err'].strip() or stored <= 0 or not math.isfinite(dtime) or dtime <= 0):
                raise ValueError(f'invalid observation: {entry}')
            rows[name] = {'bytes': stored, 'ratio_pct': stored * 100 / size, 'D_MB_s': size / dtime / 1e6}
    if rows.keys() != expected:
        raise ValueError(f'{path}: expected {sorted(expected)}, read {sorted(rows)}')
    return rows


def compare(grid, check):
    gaps = {}
    for name in sorted(AA):
        if grid[name]['bytes'] != check[name]['bytes']:
            raise ValueError(f'A/A archive size differs for {name}')
        a, b = grid[name]['D_MB_s'], check[name]['D_MB_s']
        gaps[name] = abs(a - b) / ((a + b) / 2)
    noise = max(gaps.values())
    if noise > .05:
        return {'status': 'NOISY', 'aa': gaps, 'rows': grid}
    pairs = []
    for name in sorted(GRID - {'misa77 3', 'misa77 5', 'misa77 6'}):
        a = grid[name]
        for rival in ('misa77 3', 'misa77 5', 'misa77 6'):
            b = grid[rival]
            pairs.append({'aceapex': name, 'rival': rival, 'delta_bytes': a['bytes'] - b['bytes'],
                          'D_ratio': a['D_MB_s'] / b['D_MB_s']})
    return {'status': 'CLEAN', 'aa': gaps, 'rows': grid, 'pairs': pairs}


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('root', type=Path)
    cli.add_argument('--smoke', action='store_true')
    args = cli.parse_args()
    if args.smoke:
        print(f'{len(load(args.root / "smoke", GRID, 2_097_152))} round-trip rows')
    else:
        grid = load(args.root / 'grid', GRID, N)
        print(json.dumps(compare(grid, load(args.root / 'aa', AA, N)), indent=2, allow_nan=False))
