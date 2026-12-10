#!/usr/bin/env python3
"""Stage-gated CPU2 runner for the explicit and frozen Fixed2 decoders."""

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


tb = Path.home() / 'hw-fast9-tb-20261209'
frozen_run = tb / 'frozen/evidence/fast2-step0/run.py'
spec = importlib.util.spec_from_file_location('fast2_frozen', frozen_run)
fast = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fast)
fast.PERF['core'] = '{cycles:u,instructions:u,branches:u,branch-misses:u}'
fast.PERF['traffic'] = '{ls_dispatch.ld_dispatch:u,ls_dispatch.store_dispatch:u,r5f43:u,l2_cache_req_stat.ls_rd_blk_c:u}'

CPU = 2
SIZE = 211_947_520
PAGE = 2 << 20
SOURCE = Path.home() / 'hw-crown3a-3-final-retry-20261129-01/silesia.ref.tar'
LOCK = Path.home() / 'yasha-context/tools/bench-lock'
REFS = {'misa': Path.home() / 'hw-fast2-step1-20261208/archives/silesia-misa6',
        'fast9': Path.home() / 'hw-fast2-step9-20261209/archives/silesia-paired'}


def observe(work, phase, stage, number, point, label='', group=''):
    journal = work / f'{phase}-observations.jsonl'
    moment = dict(stage=stage, number=number, point=point, label=label, group=group)
    if journal.exists():
        for line in journal.read_text().splitlines():
            row = json.loads(line)
            if row['status'] == 'CLEAN' and all(row[key] == value for key, value in moment.items()):
                return row
    archive = REFS.get(point, work / ('explicit.archive' if point == 'explicit' else 'fixed.archive'))
    seconds = 2 if group else 1
    while True:
        if fast.load1(fast.boundary(CPU)) >= .30:
            time.sleep(8)
            continue
        with tempfile.TemporaryDirectory(dir=work) as temp:
            report = Path(temp) / 'pages'
            command = ['bash', str(LOCK), '--timeout', '600', '--who', f'HW-DENSE-4-{phase}-{stage}', '--',
                       sys.executable, str(Path(__file__).resolve()), 'locked', str(work / ('bench-' + phase)),
                       str(archive), point, group, str(seconds)]
            proc = subprocess.run(command, text=True, capture_output=True,
                                  env={**os.environ, 'FAST2_PAGE_LOG': str(report)})
            if proc.returncode == 3:
                fast.record(journal, moment | dict(status='LOCK_WAIT', stderr=proc.stderr))
                continue
            proc.check_returncode()
            row = moment | json.loads(proc.stdout)
            if report.exists():
                measure_codec, *values = report.read_text().split()
                row['pages'] = pages = list(map(int, values))
            if row['status'] == 'CLEAN' and not (
                report.exists() and measure_codec == point and row['original'] == SIZE and row['seconds'] >= seconds
                and row['equal'] and row['stored'] == pages[0] == archive.stat().st_size and pages[2] >= SIZE
                and all(pages[i + 1] == (pages[i] + PAGE - 1) // PAGE * PAGE for i in (0, 2))
            ):
                row['status'] = 'ERROR'
        fast.record(journal, row)
        if row['status'] == 'ERROR':
            raise RuntimeError(row)
        if row['status'] == 'CLEAN':
            print(phase, stage, number, point, label, group, round(row['mbps'], 2), flush=True)
            return row
        time.sleep(8)


def aa(work, phase, stage):
    result = {label: [] for label in 'AB'}
    for number in range(1, 6):
        for label in ('AB' if number % 2 else 'BA'):
            result[label].append(observe(work, phase, stage, number, 'misa', label)['mbps'])
    a, b = map(median, result.values())
    gap = 100 * abs(a / b - 1)
    print(phase, stage, gap, flush=True)
    if gap > .5:
        raise RuntimeError(f'{phase} {stage} A/A failed: {gap:.4f}%')
    return gap


def main(work, phase):
    if phase == 'fixed' and not (work / 'explicit-result.json').is_file():
        raise ValueError('explicit phase must finish before Fixed2 timing')
    before = aa(work, phase, 'aa-before')
    points = ['misa', phase]
    samples = {point: [] for point in points}
    for number in range(1, 6 if phase == 'explicit' else 16):
        for point in (points if number % 2 else points[::-1]):
            samples[point].append(observe(work, phase, 'paired', number, point)['mbps'])
    rates = {point: dict(samples=values, median=median(values)) for point, values in samples.items()}
    profile = [*points, *(['fast9'] if phase == 'explicit' else ['fixed-stock'])]
    for group in ('core', 'traffic'):
        for point in profile:
            observe(work, phase, 'profile', 1, point, group=group)
    after = aa(work, phase, 'aa-after')
    result = dict(cpu=CPU, aa_before=before, aa_after=after, rates=rates)
    (work / f'{phase}-result.json').write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    if sys.argv[1] == 'locked':
        _, _, binary, archive, point, group, seconds = sys.argv
        print(json.dumps(fast.locked(binary, str(SOURCE), archive, CPU, point, group, int(seconds))))
    else:
        work = Path(sys.argv[1]).resolve()
        phase = sys.argv[2]
        if phase not in ('explicit', 'fixed'):
            raise ValueError(phase)
        with (work / 'coordinator.lock').open('a') as coordinator:
            fcntl.flock(coordinator, fcntl.LOCK_EX | fcntl.LOCK_NB)
            main(work, phase)
