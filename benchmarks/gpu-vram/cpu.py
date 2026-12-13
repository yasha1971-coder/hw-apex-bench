#!/usr/bin/env python3
"""Measure ACEAPEX CLI C/D into RAM on the CPU allocated to the CUDA pod."""

import argparse
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path


LEVELS = (1, 9, 13, 22)
THREADS = (1, 2, 4, 8, 16)
ORDER = 'ABBAAB'
CHUNK = 1024 * 1024


def digest(fd):
    result = hashlib.sha256()
    for offset in range(0, os.fstat(fd).st_size, CHUNK):
        result.update(os.pread(fd, CHUNK, offset))
    return result.hexdigest()


def byte_equal(left, right):
    size = os.fstat(left).st_size
    return size == os.fstat(right).st_size and all(
        os.pread(left, CHUNK, offset) == os.pread(right, CHUNK, offset)
        for offset in range(0, size, CHUNK)
    )


def run(cmd, fd_in, fd_out):
    os.ftruncate(fd_out, 0)
    os.lseek(fd_out, 0, os.SEEK_SET)
    argv = [*cmd, '--in', f'/proc/self/fd/{fd_in}', '--out', f'/proc/self/fd/{fd_out}']
    start = time.perf_counter_ns()
    result = subprocess.run(argv, pass_fds=(fd_in, fd_out), stdout=subprocess.DEVNULL,
                            stderr=subprocess.PIPE)
    duration = time.perf_counter_ns() - start
    if result.returncode:
        raise RuntimeError(result.stderr.decode(errors='replace'))
    return duration


def sample(binary, level, threads, core_list, raw, archive, restored):
    cpu_mask = ','.join(map(str, core_list[:threads]))
    cmd = ['taskset', '-c', cpu_mask, str(binary)]
    c = run([*cmd, 'c', '--level', str(level), '--threads', str(threads)], raw, archive)
    d = run([*cmd, 'd', '--threads', str(threads)], archive, restored)
    if not byte_equal(raw, restored):
        raise RuntimeError(f'CPU round trip differs for L{level}/t{threads}')
    return {'encode_ns': c, 'decode_ns': d, 'stored_bytes': os.fstat(archive).st_size,
            'archive_sha256': digest(archive), 'byte_equal': True}


def cpu_capacity():
    cpus = sorted(os.sched_getaffinity(0))
    cpu_max = Path('/sys/fs/cgroup/cpu.max')
    if cpu_max.exists():
        quota, period = cpu_max.read_text().split()
        count = len(cpus) if quota == 'max' else min(len(cpus), int(quota) // int(period))
    else:
        quota_path = Path('/sys/fs/cgroup/cpu/cpu.cfs_quota_us')
        period_path = quota_path.with_name('cpu.cfs_period_us')
        quota = int(quota_path.read_text()) if quota_path.exists() else -1
        count = min(len(cpus), quota // int(period_path.read_text())) if quota > 0 else len(cpus)
    return cpus, count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--smoke', action='store_true', help='round trip only; retain no timings')
    args = parser.parse_args()
    if not args.smoke and args.output.exists():
        parser.error('receipt already exists')
    cpus, capacity = cpu_capacity()
    if not args.smoke and capacity < 16:
        parser.error(f'need 16 CPUs within process affinity and cgroup quota; detected {capacity}')
    raw, archive, restored = (os.memfd_create(name) for name in ('source', 'archive', 'decoded'))
    try:
        with args.input.open('rb') as source, open(raw, 'wb', closefd=False) as target:
            while chunk := source.read(CHUNK):
                target.write(chunk)
        if not os.fstat(raw).st_size:
            raise ValueError('input is empty')
        binary = args.binary.resolve(strict=True)
        if args.smoke:
            sample(binary, 1, 1, cpus, raw, archive, restored)
            print('CPU smoke round trip: byte-equal')
            return
        fixed_sha = digest(raw)
        with args.output.open('x', encoding='utf-8') as out:
            for level in LEVELS:
                for threads in THREADS:
                    once = lambda: sample(binary, level, threads, cpus, raw, archive, restored)
                    warm = {'encode_ns': 0, 'decode_ns': 0}
                    while min(warm.values()) < 250_000_000:
                        result = once()
                        for phase in warm:
                            warm[phase] += result[phase]
                    rows = [dict(group=group, **once()) for group in ORDER]
                    if len({(row['stored_bytes'], row['archive_sha256']) for row in rows}) != 1:
                        raise RuntimeError(f'CPU archive varies across A/A for L{level}/t{threads}')
                    out.write(json.dumps({
                        'level': level, 'threads': threads, 'input_bytes': os.fstat(raw).st_size,
                        'input_sha256': fixed_sha, 'cpus': cpus[:threads], 'cpu_capacity': capacity,
                        'decode_ns': warm['decode_ns'], 'encode_ns': warm['encode_ns'],
                        'samples': rows,
                    }) + '\n')
                    out.flush()
                    print(f'CPU L{level}/t{threads}: round trips verified', flush=True)
    finally:
        for fd in (raw, archive, restored):
            os.close(fd)


if __name__ == '__main__':
    main()
