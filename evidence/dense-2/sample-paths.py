#!/usr/bin/env python3
"""Attribute baseline cycle samples to direct, checked and escape-body lines."""

from collections import Counter
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

from run import fast, LOCK, SOURCE


def capture(work):
    before = fast.boundary(0)
    if fast.load1(before) >= .30:
        return dict(status='WAIT', start=before)
    with tempfile.TemporaryDirectory(dir=work) as temp:
        control, ack = (str(Path(temp) / name) for name in ('control', 'ack'))
        os.mkfifo(control)
        os.mkfifo(ack)
        descriptors = [os.open(path, os.O_RDWR | os.O_NONBLOCK) for path in (control, ack)]
        try:
            result = subprocess.run(
                ['perf', 'record', '-q', '-e', 'cycles:u', '-c', '3000000', '-D', '-1', '--control',
                 f'fifo:{control},{ack}', '-o', str(work / 'paths.data'), '--',
                 'taskset', '-c', '0', str(work / 'bench-base'), 'measure', str(SOURCE),
                 str(work / 'base.archive'), 'dense', '2'],
                env={**os.environ, 'FAST2_PERF_CONTROL': control, 'FAST2_PERF_ACK': ack, 'LC_ALL': 'C'},
                capture_output=True, text=True, timeout=35)
        finally:
            for fd in descriptors:
                os.close(fd)
    after = fast.boundary(0)
    status = 'ERROR' if result.returncode else 'CLEAN' if fast.load1(after) < .30 else 'LOADED'
    return dict(status=status, start=before, end=after, stdout=result.stdout, stderr=result.stderr)


def summarize(work):
    perf = subprocess.run(['perf', 'script', '-i', str(work / 'paths.data'), '-F', 'period,ip'],
                          capture_output=True, text=True, check=True)
    if perf.stderr:
        raise ValueError(perf.stderr)
    weights = Counter()
    for line in perf.stdout.splitlines():
        period, ip = line.split()
        weights[int(ip, 16)] += int(period)
    lines = (work / 'dense.h').read_text().splitlines()
    direct = next(i for i, line in enumerate(lines, 1) if line.startswith('inline bool direct'))
    checked = next(i for i, line in enumerate(lines, 1) if line.startswith('inline bool checked'))
    frame = next(i for i, line in enumerate(lines, 1) if line.startswith('inline bool decode_frame'))
    escape = next(i for i, line in enumerate(lines, 1) if 'if (code == escape)' in line)
    locations = subprocess.check_output(['addr2line', '-a', '-i', '-e', str(work / 'bench-base'),
                                         *(hex(ip) for ip in weights)], text=True)
    attribution = Counter()
    ip, source = None, set()

    def category(source):
        if any(escape < line < escape + 4 for line in source):
            return 'escape_body'
        if any(checked <= line < frame for line in source):
            return 'checked_other'
        if any(direct <= line < checked for line in source):
            return 'direct'
        return 'other'

    for line in locations.splitlines():
        if line.startswith('0x'):
            if ip is not None:
                attribution[category(source)] += weights[ip]
            ip, source = int(line, 16), set()
        elif match := re.search(r'dense\.h:(\d+)', line):
            source.add(int(match[1]))
    if ip is not None:
        attribution[category(source)] += weights[ip]
    if not weights or sum(weights.values()) != sum(attribution.values()):
        raise RuntimeError('incomplete cycle sample attribution')
    (work / 'path-cycles.json').write_text(json.dumps(dict(attribution), indent=2) + '\n')


if __name__ == '__main__':
    work = Path(sys.argv[2]).resolve()
    if sys.argv[1] == 'locked':
        print(json.dumps(capture(work)))
    else:
        while True:
            if fast.load1(fast.boundary(0)) >= .30:
                time.sleep(8)
                continue
            proc = subprocess.run(['bash', str(LOCK), '--timeout', '600', '--who', 'HW-DENSE-2-paths', '--',
                                   sys.executable, __file__, 'locked', str(work)], text=True, capture_output=True)
            if proc.returncode == 3:
                fast.record(work / 'path-samples.jsonl', dict(status='LOCK_WAIT', stderr=proc.stderr))
                continue
            proc.check_returncode()
            result = json.loads(proc.stdout)
            fast.record(work / 'path-samples.jsonl', result)
            if result['status'] == 'ERROR':
                raise RuntimeError(result)
            if result['status'] == 'CLEAN':
                if not result['stdout'].strip().endswith('\tbyte-equal'):
                    raise RuntimeError('sample decode did not match original')
                summarize(work)
                break
            time.sleep(8)
