#!/usr/bin/env python3
"""One-core paired screening of byte-qualified fixed commands on ace-core."""

import fcntl
import importlib.util
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
import tempfile
import time


frozen_run = Path.home() / 'hw-fast9-tb-20261209/frozen/evidence/fast2-step0/run.py'
spec = importlib.util.spec_from_file_location('fast2_frozen', frozen_run)
fast = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fast)
fast.PERF['core'] = '{cycles:u,instructions:u,branches:u,branch-misses:u}'

SIZE = 211_947_520
PAGE = 2 << 20
SOURCE = Path.home() / 'hw-crown3a-3-final-retry-20261129-01/silesia.ref.tar'
MISA = Path.home() / 'hw-fast2-step1-20261208/archives/silesia-misa6'
LOCK = Path.home() / 'yasha-context/tools/bench-lock'


def observe(work, stage, number, point, label='', group=''):
    journal = work / 'observations.jsonl'
    moment = dict(stage=stage, number=number, point=point, label=label, group=group)
    if journal.exists():
        for line in journal.read_text().splitlines():
            row = json.loads(line)
            if row['status'] == 'CLEAN' and all(row[key] == value for key, value in moment.items()):
                return row
    binary = work / 'bench-fixed'
    archive = MISA if point == 'misa' else work / (point + '.archive')
    codec = 'misa' if point == 'misa' else 'table'
    seconds = 2 if group else 1
    while True:
        if fast.load1(fast.boundary(0)) >= .30:
            time.sleep(8)
            continue
        with tempfile.TemporaryDirectory(dir=work) as temp:
            report = Path(temp) / 'pages'
            command = ['bash', str(LOCK), '--timeout', '600', '--who', 'HW-DENSE-3-' + stage, '--',
                       sys.executable, str(Path(__file__).resolve()), 'locked', str(binary), str(archive), codec,
                       group, str(seconds)]
            proc = subprocess.run(command, text=True, capture_output=True,
                                  env={**os.environ, 'FAST2_PAGE_LOG': str(report)})
            if proc.returncode == 3:
                fast.record(journal, moment | dict(status='LOCK_WAIT', stderr=proc.stderr))
                continue
            proc.check_returncode()
            row = moment | json.loads(proc.stdout)
            if report.exists():
                measure_codec, *pages = report.read_text().split()
                row['pages'] = pages = list(map(int, pages))
            if row['status'] == 'CLEAN':
                if not (report.exists() and measure_codec == codec and row['original'] == SIZE and row['seconds'] >= seconds
                        and row['equal'] and row['stored'] == pages[0] == archive.stat().st_size and pages[2] >= SIZE
                        and all(pages[i + 1] == (pages[i] + PAGE - 1) // PAGE * PAGE for i in (0, 2))):
                    row['status'] = 'ERROR'
        fast.record(journal, row)
        if row['status'] == 'ERROR':
            raise RuntimeError(row)
        if row['status'] == 'CLEAN':
            print(stage, number, point, label, group, round(row['mbps'], 2), flush=True)
            return row
        time.sleep(8)


def aa(work, stage):
    result = {label: [] for label in 'AB'}
    for number in range(1, 6):
        for label in ('AB' if number % 2 else 'BA'):
            result[label].append(observe(work, stage, number, 'misa', label)['mbps'])
    a, b = map(median, result.values())
    gap = 100 * abs(a / b - 1)
    print(stage, gap, flush=True)
    if gap > .5:
        raise RuntimeError(f'{stage} A/A failed: {gap:.4f}%')
    return gap


def sample(work, stage, points, rounds):
    result = {point: [] for point in points}
    for number in range(1, rounds + 1):
        for point in (points if number % 2 else points[::-1]):
            result[point].append(observe(work, stage, number, point)['mbps'])
    return {point: dict(samples=values, median=median(values)) for point, values in result.items()}


def main(work, candidates):
    points = ['misa', *candidates]
    sizes = {point: (MISA if point == 'misa' else work / (point + '.archive')).stat().st_size for point in points}
    if not candidates or any(sizes[point] * 1000 > SIZE * 326 for point in candidates):
        raise ValueError('byte gate failed')
    before = aa(work, 'aa-before')
    screen = sample(work, 'screen', points, 5)
    for point in points:
        observe(work, 'core', 1, point, group='core')
    eligible = [point for point in candidates if screen[point]['median'] >= 7000 and sizes[point] <= sizes['misa']]
    confirm = None
    if eligible:
        best = max(eligible, key=lambda point: (screen[point]['median'], -sizes[point]))
        confirm = {'point': best, 'results': sample(work, 'confirm', ['misa', best], 15)}
    after = aa(work, 'aa-after')
    result = dict(aa_before=before, aa_after=after, screen=screen, sizes=sizes, confirm=confirm)
    (work / 'result.json').write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    if sys.argv[1] == 'locked':
        _, _, binary, archive, point, group, seconds = sys.argv
        print(json.dumps(fast.locked(binary, str(SOURCE), archive, 0, point, group, int(seconds))))
    else:
        work = Path(sys.argv[1]).resolve()
        with (work / 'coordinator.lock').open('a') as coordinator:
            fcntl.flock(coordinator, fcntl.LOCK_EX | fcntl.LOCK_NB)
            main(work, sys.argv[2:])
