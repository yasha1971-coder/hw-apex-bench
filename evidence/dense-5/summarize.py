#!/usr/bin/env python3
"""Validate the Heavy paired journal and normalize both PMU profiles."""

from collections import Counter
import json
from pathlib import Path
from statistics import median
import sys


ORIGINAL = 211_947_520
STORED = 68_541_226
HUGE_PAGE = 2 << 20
EVENTS = {
    'cycles:u': 'cycles', 'instructions:u': 'instructions', 'branches:u': 'branches',
    'branch-misses:u': 'branch_misses', 'ls_dispatch.ld_dispatch:u': 'loads',
    'ls_dispatch.store_dispatch:u': 'stores', 'r5f43:u': 'l1_fills',
    'l2_cache_req_stat.ls_rd_blk_c:u': 'l2_misses',
}


def main(root):
    result = json.loads((root / 'heavy-result.json').read_text())
    rows = [json.loads(line) for line in (root / 'heavy-observations.jsonl').read_text().splitlines()]
    clean = [row for row in rows if row['status'] == 'CLEAN']
    if result['cpu'] != 2 or len(clean) != 34 or any(
        not row['equal'] or row['stored'] != STORED or row['original'] != ORIGINAL for row in clean
    ):
        raise ValueError('CPU, sample count or byte contract')
    for row in clean:
        archived, archive_backing, output, output_backing = row['pages']
        if (archived != STORED or output < ORIGINAL or
                any(backing != (size + HUGE_PAGE - 1) // HUGE_PAGE * HUGE_PAGE
                    for size, backing in ((archived, archive_backing), (output, output_backing))) or
                any(float(row[boundary]['loadavg'].split()[0]) >= .30 for boundary in ('start', 'end')) or
                row['seconds'] < (2 if row['stage'] == 'profile' else 1)):
            raise ValueError('page backing, load or duration contract')
    for stage, key in [('aa-before', 'aa_before'), ('aa-after', 'aa_after')]:
        by_label = [[row['mbps'] for row in clean if row['stage'] == stage and row['label'] == label]
                    for label in 'AB']
        if [len(values) for values in by_label] != [5, 5]:
            raise ValueError('incomplete A/A')
        a, b = map(median, by_label)
        gap = abs(100 * (a / b - 1))
        if gap > .5 or abs(gap - result[key]) > 1e-10:
            raise ValueError('invalid A/A')
    paired = [row for row in clean if row['stage'] == 'paired']
    pairs = []
    for number in range(1, 6):
        observations = [row for row in paired if row['number'] == number]
        points = ['misa', 'heavy'] if number % 2 else ['heavy', 'misa']
        if [row['point'] for row in observations] != points:
            raise ValueError(f'unexpected order in pair {number}')
        rates = {row['point']: row['mbps'] for row in observations}
        pairs.append(rates['heavy'] / rates['misa'])
    profiles = {}
    for point in ('misa', 'heavy'):
        rates = [row['mbps'] for row in clean if row['stage'] == 'paired' and row['point'] == point]
        if len(rates) != 5 or result['rates'][point] != dict(samples=rates, median=median(rates)):
            raise ValueError('incomplete paired observations')
        counters = {}
        for row in clean:
            if row['stage'] != 'profile' or row['point'] != point:
                continue
            for line in row['perf'].splitlines():
                fields = line.split(';')
                if len(fields) < 5 or fields[2] not in EVENTS:
                    continue
                count, _, event, _, coverage, *_ = fields
                name = EVENTS[event]
                if float(coverage) != 100 or name in counters:
                    raise ValueError(f'counter coverage for {point}: {name}')
                counters[name] = int(count) / (row['iterations'] * ORIGINAL)
        if counters.keys() != set(EVENTS.values()):
            raise ValueError(f'incomplete profile for {point}')
        profiles[point] = counters
    speed = result['rates']['heavy']['median']
    branch = 'new-encoder' if speed >= 8000 else 'instruction-diagnosis' if speed < 5000 else 'inconclusive'
    print(json.dumps(dict(result, paired_ratios=pairs, paired_ratio_median=median(pairs),
                          counters_per_byte=profiles, statuses=Counter(row['status'] for row in rows),
                          decision=branch), indent=2))


if __name__ == '__main__':
    main(Path(sys.argv[1]))
