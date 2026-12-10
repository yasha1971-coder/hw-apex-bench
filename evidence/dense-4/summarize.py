#!/usr/bin/env python3
"""Check recorded controls and normalize grouped counters to decoded bytes."""

import json
from pathlib import Path
from statistics import median
import sys


SOURCE_BYTES = 211_947_520
COUNTS = {
    'misa': SOURCE_BYTES * 63.9 / 1024,
    'fast9': 11_461_000,
    'explicit': 15_166_083,
    'fixed': 15_166_083,
    'fixed-stock': 15_166_083,
}
EVENTS = {
    'cycles:u': 'cycles', 'instructions:u': 'instructions', 'branches:u': 'branches',
    'branch-misses:u': 'branch_misses', 'ls_dispatch.ld_dispatch:u': 'loads',
    'ls_dispatch.store_dispatch:u': 'stores', 'r5f43:u': 'l1d_fills',
    'l2_cache_req_stat.ls_rd_blk_c:u': 'l2_misses',
}


def summarize(root, phase, pairs):
    result = json.loads((root / f'{phase}-result.json').read_text())
    if result['cpu'] != 2 or max(result['aa_before'], result['aa_after']) > .5:
        raise ValueError(f'{phase} failed the arbiter')
    rows = [json.loads(line) for line in (root / f'{phase}-observations.jsonl').read_text().splitlines()]
    clean = [row for row in rows if row['status'] == 'CLEAN']
    if any(not row['equal'] or not row['pages'] for row in clean):
        raise ValueError('missing round trip or backing')
    for stage, key in [('aa-before', 'aa_before'), ('aa-after', 'aa_after')]:
        values = [[row['mbps'] for row in clean if row['stage'] == stage and row['label'] == label]
                  for label in 'AB']
        if [len(value) for value in values] != [5, 5]:
            raise ValueError(f'{phase} {stage} incomplete')
        a, b = map(median, values)
        if abs(100 * abs(a / b - 1) - result[key]) > 1e-10:
            raise ValueError(f'{phase} {stage} ledger changed')
    for point in ('misa', phase):
        rates = [row['mbps'] for row in clean if row['stage'] == 'paired' and row['point'] == point]
        if len(rates) != pairs or result['rates'][point] != dict(samples=rates, median=median(rates)):
            raise ValueError(f'{phase} incomplete timing for {point}')

    profile = {}
    for row in clean:
        if row['stage'] != 'profile':
            continue
        point = row['point']
        counts = profile.setdefault(point, {})
        for line in row['perf'].splitlines():
            fields = line.split(';')
            if len(fields) < 5 or fields[2] not in EVENTS:
                continue
            value, _, event, _, coverage, *_ = fields
            key = EVENTS[event]
            if float(coverage) != 100 or key in counts:
                raise ValueError(f'counter coverage: {point} {key}')
            count = int(value) / row['iterations']
            counts[key] = {'per_byte': count / SOURCE_BYTES, 'per_command': count / COUNTS[point]}
        counts['profile_' + row['group'] + '_mbps'] = row['mbps']
    if len(profile) != 3 or any(any(key not in counters for key in EVENTS.values()) for counters in profile.values()):
        raise ValueError(f'{phase} missing profile values')
    return dict(result, profile=profile, status_counts={status: sum(row['status'] == status for row in rows)
                                                       for status in sorted({row['status'] for row in rows})})


if __name__ == '__main__':
    root = Path(sys.argv[1])
    print(json.dumps({phase: summarize(root, phase, pairs) for phase, pairs in [('explicit', 5), ('fixed', 15)]}, indent=2))
