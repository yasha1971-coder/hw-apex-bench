#!/usr/bin/env python3
"""Pair two Heavy decoders on the same immutable archive and CPU2."""

import fcntl
import importlib.util
import json
from pathlib import Path
from statistics import median
import sys


def main(arbiter, work):
    spec = importlib.util.spec_from_file_location('dense4_arbiter', arbiter)
    stand = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(stand)
    stand.REFS['heavy'] = stand.REFS['misa']
    phase = 'heavy'
    before = stand.aa(work, phase, 'aa-before')
    points = ['misa', 'heavy']
    samples = {point: [] for point in points}
    for number in range(1, 6):
        for point in (points if number % 2 else points[::-1]):
            samples[point].append(stand.observe(work, phase, 'paired', number, point)['mbps'])
    for group in ('core', 'traffic'):
        for point in points:
            stand.observe(work, phase, 'profile', 1, point, group=group)
    after = stand.aa(work, phase, 'aa-after')
    result = dict(cpu=stand.CPU, aa_before=before, aa_after=after,
                  rates={point: dict(samples=values, median=median(values)) for point, values in samples.items()})
    (work / 'heavy-result.json').write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    arbiter, work = (Path(x).resolve() for x in sys.argv[1:])
    with (work / 'coordinator.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        main(arbiter, work)
