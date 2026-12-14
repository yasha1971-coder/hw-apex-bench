#!/usr/bin/env python3
"""Validate H100 receipts before rendering qualified comparison rows."""

import argparse
import hashlib
import json
import math
import re
import tarfile
from pathlib import Path
from statistics import median


LEVELS = (1, 9, 13, 22)
THREADS = (1, 2, 4, 8, 16)
GPU_FILES = ('chr1-aceapex.jsonl', 'chr1-nvcomp.jsonl', 'chr1-dietgpu.jsonl')
CORPORA = ('hprc-prefixes.fa', 'git-snapshots.tar-concat', 'nasa-http-jul95.log')
DISK_PATHS = {'raw-disk-h2d', 'aceapex-disk-h2d-decode', 'zstd-long31-cpu-disk-h2d', 'nvcomp-zstd-disk-h2d-decode'}
SILESIA = 'a667bac80089b3d04d5496772149e632f0758974b0579d743cd8d6e5e0d63eb2'
CHR1 = '04ee6db2e94ccc4daddc168453189d8c17a01454ba67ac0443a73a0401408ee0'
VOLUME_FASTQ = '4904f5398e602a1e7fb0f9490897f7dc2bbf36d4faf045e33dd8d0770284cf60'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(bundle, name):
    entries = [entry for entry in bundle.getmembers() if entry.name == 'results/' + name]
    require(len(entries) == 1 and entries[0].isfile() and entries[0].size < 16 * 1024 * 1024,
            f'invalid receipt member: {name}')
    return bundle.extractfile(entries[0]).read().decode('utf-8')


def json_lines(bundle, name):
    return [json.loads(line) for line in read(bundle, name).splitlines() if line]


def times(values, groups):
    require(len(values) == len(groups) and groups.count('A') == groups.count('B') >= 3, 'invalid A/A sample count')
    require(all(math.isfinite(value) and value > 0 for value in values), 'nonpositive or nonfinite time')
    a, b = (median(value for value, g in zip(values, groups) if g == group) for group in 'AB')
    p99 = sorted(values)[math.ceil(.99 * len(values)) - 1]
    return median(values), p99, abs(b / a - 1)


def speed(bytes_, elapsed, gap, limit=.05):
    return f'{bytes_ / elapsed / 1e6:,.3f}' if gap <= limit else '—'


def gpu_table(bundle, lines, diagnostics):
    rows = [row for file in GPU_FILES for row in json_lines(bundle, file)]
    expected = {'aceapex-vram', 'aceapex-pinned-h2d-decode', 'raw-pinned-h2d', 'aceapex-window-batch',
                'nvcomp-lz4-vram', 'nvcomp-gdeflate-vram', 'nvcomp-zstd-vram', 'nvcomp-ans-vram', 'dietgpu-ans-vram'}
    require(len(rows) == len(expected) and {row['path'] for row in rows} == expected, 'GPU grid differs')
    lines += ['## Resident decode and pinned transfers · hg38 chr1', '',
              '| Path | Stored B | Stored % | Scratch allocation B | D p50 GB/s | A/A |',
              '|---|---:|---:|---:|---:|---:|']
    for row in rows:
        require(row['byte_equal'] is True, 'GPU byte equality failed')
        if row['path'] == 'aceapex-window-batch':
            continue  # The paired window table uses one clock and seed for all codecs.
        require(row['raw_bytes'] == 253935557 and row['stored_bytes'] > 0, 'incorrect hg38 full input')
        med, _, gap = times(row['samples_ms'], 'AAAAABBBBB')
        if gap > .05:
            diagnostics.append(f'{row["path"]}: A/A {gap:.3%}.')
            continue
        lines.append(f'| {row["path"]} | {row["stored_bytes"]:,} | '
                     f'{row["stored_bytes"] / row["raw_bytes"]:.3%} | {row["temp_bytes"]:,} | '
                     f'{speed(row["raw_bytes"], med, gap)} | {gap:.3%} |')
    lines.extend(['', 'ACEAPEX and the CUDA comparators restored the original bytes. Scratch is the supplied allocation. '
                  'The nvCOMP and DietGPU rows use 64 KiB chunks.'])


def windows_table(bundle, lines, diagnostics):
    lines.extend(['', '## 10,000 paired 16 KiB windows · hg38 chr1', '',
                  '| Path | Stored B incl. index | Batch p50 ms | Batch p99 ms | Windows/s | A/A |',
                  '|---|---:|---:|---:|---:|---:|'])
    values, groups, seen = [], '', set()
    for line in read(bundle, 'chr1-windows.txt').splitlines():
        cols = line.split('\t')
        if cols[0] == 'A1SAMPLE':
            groups += cols[1]
            values.append(float(cols[2]) * 1000)
        elif cols[0] == 'A1ROW':
            _, _, codec, n, window, stored, *_, integrity = cols
            require((n, window, integrity) == ('10000', '16384', 'ok'), 'window verification failed')
            require(len(values) == 100 and codec not in seen, 'window receipt grid differs')
            seen.add(codec)
            med, p99, gap = times(values, groups)
            if gap <= .05:
                lines.append(f'| {codec} | {int(stored):,} | {med:.3f} | {p99:.3f} | {1e7/med:,.0f} | {gap:.3%} |')
            else:
                diagnostics.append(f'{codec} windows: A/A {gap:.3%}.')
            values, groups = [], ''
    require(seen == {'ace', 'zstd', 'lz4'} and not values, 'incomplete paired window receipt')


def cpu_table(bundle, lines, diagnostics):
    lines.extend(['', '## CPU API throughput on the same pod · Silesia', '',
                  '| Level | Threads | Stored B | C GB/s | D GB/s | C A/A | D A/A |',
                  '|---:|---:|---:|---:|---:|---:|---:|'])
    rows = json_lines(bundle, 'cpu-abba.jsonl')
    expected = {(level, t) for level in LEVELS for t in THREADS}
    require(len(rows) == len(expected) and {(r['level'], r['threads']) for r in rows} == expected, 'CPU grid differs')
    for row in rows:
        level, t = row['level'], row['threads']
        samples = row['samples']
        require(row['input_sha256'] == SILESIA and row['input_bytes'] == 211947520, 'incorrect Silesia input')
        require(row['cpu_capacity'] >= 16 and len(set(row['cpus'])) == t, 'CPU capacity or affinity differs')
        require(row['warm_encode_ns'] >= 250e6 and row['warm_decode_ns'] >= 250e6, 'CPU warm-up below 250 ms')
        require(all(r['byte_equal'] is True for r in samples), 'CPU byte equality failed')
        require(len({(r['stored_bytes'], r['archive_sha256']) for r in samples}) == 1, 'CPU archive not stable')
        groups = ''.join(r['group'] for r in samples)
        require(groups == 'ABBAAB', 'CPU A/A order differs')
        c_m, _, c_aa = times([r['encode_ns'] / 1e6 for r in samples], groups)
        d_m, _, d_aa = times([r['decode_ns'] / 1e6 for r in samples], groups)
        cap = .02 if t == 1 else .05
        if max(c_aa, d_aa) > cap:
            diagnostics.append(f'L{level}/t{t}: C A/A {c_aa:.3%}, D A/A {d_aa:.3%}.')
        lines.append(f'| {level} | {t} | {samples[0]["stored_bytes"]:,} | '
                     f'{speed(row["input_bytes"], c_m, c_aa, cap)} | {speed(row["input_bytes"], d_m, d_aa, cap)} | '
                     f'{c_aa:.3%} | {d_aa:.3%} |')


def disk_table(bundle, lines, diagnostics, volume_backed):
    lines.extend(['', '## Container disk to ready bytes in VRAM', '',
                  '| Corpus | Path | Stored B | Read B p50 | p50 ms | p99 ms | A/A |',
                  '|---|---|---:|---:|---:|---:|---:|'])
    corpora = CORPORA + (('clean.fastq',) if volume_backed else ())
    for corpus in corpora:
        manifest = read(bundle, corpus + '.input.txt').splitlines()
        raw = int(manifest[1].split()[0])
        if corpus == 'clean.fastq':
            require(raw == 1339040170 and manifest[0].split()[0] == VOLUME_FASTQ, 'incorrect volume FASTQ')
        rows = json_lines(bundle, corpus + '.disk.jsonl')
        require(len(rows) == 4 and {r['path'] for r in rows} == DISK_PATHS, 'cold disk grid differs')
        for row in rows:
            require(row['raw_bytes'] == raw and row['byte_equal'] is True, 'disk path verification failed')
            reads = row['read_bytes']
            require(len(reads) == 6 and all(isinstance(n, int) and n >= 0 for n in reads), 'invalid disk read counts')
            med, p99, gap = times(row['samples_ms'], 'ABBAAB')
            if min(reads) < .95 * row['stored_bytes'] or gap > .05:
                diagnostics.append(f'{corpus} / {row["path"]}: A/A {gap:.3%}; cold read bytes {min(reads):,} minimum.')
                continue
            lines.append(f'| {corpus} | {row["path"]} | {row["stored_bytes"]:,} | '
                         f'{round(median(reads)):,} | {med:.3f} | {p99:.3f} | {gap:.3%} |')
    lines.extend(['', 'HPRC comprises three prefixes of up to 128 MiB each. The Git corpus concatenates three source-tree '
                  'snapshots. Disk read bytes are kernel accounting on the pod, including read-ahead.'])
    if volume_backed:
        lines.append('The HPRC and FASTQ inputs were staged from the network volume to the same container disk used for timing.')


def render(directory, expected_bench, expected_codec):
    lifecycle = json.loads((directory / 'lifecycle.json').read_text())
    require(lifecycle['confirmed_deleted'] is True, 'pod teardown unverified')
    volume_backed = lifecycle['persistent_storage_requested']
    if volume_backed:
        run_directory = lifecycle['volume_receipt_directory']
        require(lifecycle['network_volume_region'] == 'EUR-IS-3' and
                re.fullmatch(r'hw-gpu-vram-[0-9]+-[0-9]+-[a-f0-9]{10}', run_directory),
                'network volume provenance incomplete')
    receipt = directory / 'receipt.tar.gz'
    with receipt.open('rb') as inp:
        require(hashlib.file_digest(inp, 'sha256').hexdigest() == lifecycle['receipt_sha256'], 'receipt SHA-256 differs')
    with tarfile.open(receipt) as bundle:
        state = json.loads(read(bundle, 'state.json'))
        require(state == {'status': 0, 'benchmark_sha': expected_bench, 'codec_sha': expected_codec},
                'worker stopped early or source identity differs')
        require('H100' in read(bundle, 'gpu.csv'), 'GPU receipt identifies a different host')
        require(CHR1 in read(bundle, 'input-digests.txt') and SILESIA in read(bundle, 'input-digests.txt'), 'input fingerprints differ')
        require(CHR1 in read(bundle, 'g1-cpu.txt') and 'negative header control PASS' in read(bundle, 'worker.log'),
                'CPU/GPU same-archive checks incomplete')
        versions = read(bundle, 'build-versions.txt')
        require(f'aceapex_commit={expected_codec}' in versions, 'codec version receipt differs')
        lines = ['# ACEAPEX on one H100: CPU and GPU', '',
                 f'Benchmark commit `{expected_bench}`. ACEAPEX commit `{expected_codec}`.', '',
                 'G1 passed. CPU and GPU restored the same hg38 chr1 ACEAPEX open archive byte for byte. '
                 'The GPU rejected the altered header.', '',
                 'The pinned source exposes GPU decode and windows. Production GPU encode and direct compressed search are unavailable.', '',
                 '```text', read(bundle, 'gpu.csv').strip(), versions.strip(), '```', '',
                 f'Runpod ${lifecycle["compute_rate_usd_h"]:.2f}/h; '
                 f'{lifecycle["controller_elapsed_s"]/3600:.3f} controller hours; '
                 f'compute upper estimate ${lifecycle["compute_cost_upper_estimate_usd"]:.2f}. Pod deletion confirmed.', '']
        diagnostics = []
        gpu_table(bundle, lines, diagnostics)
        windows_table(bundle, lines, diagnostics)
        cpu_table(bundle, lines, diagnostics)
        disk_table(bundle, lines, diagnostics, volume_backed)
    if diagnostics:
        lines.extend(['', '## Withheld timings', '', *(f'- {note}' for note in diagnostics)])
    (directory / 'TABLE.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('benchmark_sha')
    parser.add_argument('codec_sha')
    args = parser.parse_args()
    render(args.directory, args.benchmark_sha, args.codec_sha)
