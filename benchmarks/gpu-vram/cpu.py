#!/usr/bin/env python3
"""Measure the ACEAPEX C ABI with all I/O buffers resident in RAM."""

import argparse
import ctypes as c
import hashlib
import json
import os
import time
from pathlib import Path


LEVELS = (1, 9, 13, 22)
THREADS = (1, 2, 4, 8, 16)
ORDER = 'ABBAAB'


def bind(library, name, args, result):
    function = getattr(library, name)
    function.argtypes = args
    function.restype = result
    return function


class MemoryCodec:
    def __init__(self, library, data):
        codec = c.CDLL(str(library))
        args = [c.c_void_p, c.c_size_t, c.c_void_p, c.c_size_t]
        self.compress = bind(codec, 'aceapex_compress', args + [c.c_int, c.c_int], c.c_int64)
        self.decompress = bind(codec, 'aceapex_decompress_mt', args + [c.c_int], c.c_int64)
        bound = bind(codec, 'aceapex_compress_bound', [c.c_size_t], c.c_size_t)
        self.memcmp = bind(c.CDLL(None), 'memcmp', [c.c_void_p, c.c_void_p, c.c_size_t], c.c_int)
        self.raw = data
        self.archive = c.create_string_buffer(bound(len(data)))
        self.restored = c.create_string_buffer(len(data))

    def encode(self, level, threads):
        start = time.perf_counter_ns()
        packed = self.compress(self.raw, len(self.raw), self.archive, len(self.archive), level, threads)
        elapsed = time.perf_counter_ns() - start
        if not 0 < packed <= len(self.archive):
            raise RuntimeError(f'ACEAPEX L{level}/t{threads} compression error {packed}')
        return elapsed, packed

    def decode(self, packed, threads):
        start = time.perf_counter_ns()
        size = self.decompress(self.archive, packed, self.restored, len(self.restored), threads)
        elapsed = time.perf_counter_ns() - start
        if size != len(self.raw) or self.memcmp(self.raw, self.restored, size):
            raise RuntimeError(f'ACEAPEX t{threads} decoded output differs from input')
        return elapsed

    def sample(self, level, threads, group):
        c_ns, packed = self.encode(level, threads)
        d_ns = self.decode(packed, threads)
        archive = (c.c_char * packed).from_buffer(self.archive)
        return {'group': group, 'encode_ns': c_ns, 'decode_ns': d_ns, 'stored_bytes': packed,
                'archive_sha256': hashlib.sha256(archive).hexdigest(), 'byte_equal': True}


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


def measure(codec, cpus, capacity, output):
    raw = codec.raw
    fixed_sha = hashlib.sha256(raw).hexdigest()
    with output.open('x', encoding='utf-8') as stream:
        for level in LEVELS:
            for threads in THREADS:
                pinned = cpus[:threads]
                os.sched_setaffinity(0, pinned)
                warmed_c = warmed_d = 0
                while warmed_c < 250_000_000:
                    elapsed, packed = codec.encode(level, threads)
                    warmed_c += elapsed
                while warmed_d < 250_000_000:
                    warmed_d += codec.decode(packed, threads)
                rows = [codec.sample(level, threads, group) for group in ORDER]
                if len({(row['stored_bytes'], row['archive_sha256']) for row in rows}) != 1:
                    raise RuntimeError(f'CPU archive varies across A/A for L{level}/t{threads}')
                stream.write(json.dumps({'level': level, 'threads': threads, 'input_bytes': len(raw),
                    'input_sha256': fixed_sha, 'cpus': pinned, 'cpu_capacity': capacity,
                    'warm_decode_ns': warmed_d, 'warm_encode_ns': warmed_c, 'samples': rows}) + '\n')
                stream.flush()
                print(f'CPU L{level}/t{threads}: round trips verified', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('library', type=Path)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--smoke', action='store_true', help='round trip only; retain no timings')
    args = parser.parse_args()
    cpus, capacity = cpu_capacity()
    if not args.smoke and capacity < 16:
        parser.error(f'need 16 CPUs within process affinity and cgroup quota; detected {capacity}')
    raw = args.input.read_bytes()
    if not raw:
        parser.error('input is empty')
    codec = MemoryCodec(args.library.resolve(strict=True), raw)
    try:
        if args.smoke:
            os.sched_setaffinity(0, cpus[:1])
            for level in LEVELS:
                codec.sample(level, 1, 'A')
            print('CPU smoke round trips at all four levels: byte-equal')
        else:
            measure(codec, cpus, capacity, args.output)
    finally:
        os.sched_setaffinity(0, cpus)


if __name__ == '__main__':
    main()
