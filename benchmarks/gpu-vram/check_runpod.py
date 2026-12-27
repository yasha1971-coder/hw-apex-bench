#!/usr/bin/env python3
"""Probe lifecycle and ambiguous-create handling with no provider requests."""

import gzip
import hashlib
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from urllib.error import URLError

import runpod


IMAGE = 'nvidia/cuda:test@sha256:' + '1' * 64


def check(case):
    volume_case = case in {'volume', 'different_mount', 'different_region', 'trunk3'}
    accepted = case in {'normal', 'volume', 'trunk3'}
    with tempfile.TemporaryDirectory() as directory:
        args = SimpleNamespace(image=IMAGE, benchmark_sha='a' * 40, codec_sha='b' * 40,
                               owner='1-1', output=Path(directory),
                               volume_id_sha256='e' * 64 if volume_case else None)
        if case == 'trunk3':
            args.worker = 'trunk-gpu-3'
            args.codec_sha = runpod.TRUNK3_CODEC_SHA
            args.volume_id_sha256 = runpod.TRUNK3_VOLUME_SHA

        def api(key, method, route, expected, request=None):
            assert key == 'mock-secret' and method == 'POST' and route == '/pods'
            assert request['gpu']['count'] == 1 and request['gpu']['minVcpuCountPerGpu'] == 16
            assert 'GPU_BENCH_RECEIPT_KEY' in request['env'] and 'mock-secret' not in str(request)
            assert request['restarts'] == {'policy': 'NEVER', 'terminateOnExit': True}
            assert request['entrypoint'][2] == '150m'
            if case == 'trunk3':
                assert 'code/benchmarks/trunk-gpu-3/worker.sh' in request['cmd'][0]
            if volume_case:
                assert request['mounts'] == {'network': [{'volumeId': 'mock-volume', 'path': '/workspace'}]}
                assert request['dataCenterIds'] == ['EUR-IS-3']
                assert request['env']['GPU_BENCH_VOLUME_RUN'] == request['name']
            else:
                assert 'mounts' not in request and request['env'].keys() == {'GPU_BENCH_RECEIPT_KEY'}
            if case == 'lost_create':
                raise URLError('connection lost')
            if case == 'rejected':
                return 422, None
            mounts = request.get('mounts', {})
            if case == 'different_mount':
                mounts = {**mounts, 'persistent': {'size': 50, 'path': '/other'}}
            return 201, {'id': 'mockpod', 'stopAt': request['stopAt'], 'restarts': request['restarts'],
                         'mounts': mounts, 'cost': 99 if case == 'excess_rate' else 4.39,
                         'dataCenterId': 'US-TX-3' if case == 'different_region' else 'EUR-IS-3'}

        def download(_id, _token, _deadline, path):
            if case == 'failed_result':
                raise TimeoutError('no result')
            path.write_bytes(b'mock receipt')
            return 'receipt-sha'

        with (mock.patch.object(runpod, 'api', side_effect=api) as called,
              mock.patch.object(runpod, 'volume_read', return_value='mock-volume') as volume,
              mock.patch.object(runpod, 'lookup', return_value='mockpod') as lookup,
              mock.patch.object(runpod, 'delete') as delete,
              mock.patch.object(runpod, 'download_result', side_effect=download) as receipt,
              mock.patch.object(runpod.time, 'sleep')):
            error = None
            try:
                runpod.run(args, 'mock-secret')
            except (RuntimeError, URLError, TimeoutError) as e:
                error = e
            assert called.call_count == 1 and (error is None) == accepted
            assert volume.called == volume_case
            assert lookup.called == (case == 'lost_create')
            assert delete.called == (case != 'rejected')
            assert receipt.called == (accepted or case == 'failed_result')
            record = json.loads((args.output / 'lifecycle.json').read_text())
            assert record['confirmed_deleted'] == delete.called
            assert bool(record['receipt_sha256']) == accepted
            assert record['persistent_storage_requested'] == volume_case
            if case == 'trunk3':
                assert record['worker'] == 'trunk-gpu-3' and record['codec_sha'] == runpod.TRUNK3_CODEC_SHA
                assert record['native_compute_ceiling_usd'] < record['authorized_budget_usd'] == 15


def trunk3_invalid():
    for change in ({'owner': '1-2'}, {'codec_sha': 'b' * 40}, {'volume_id_sha256': None}):
        args = SimpleNamespace(worker='trunk-gpu-3', owner='1-1', codec_sha=runpod.TRUNK3_CODEC_SHA,
                               volume_id_sha256=runpod.TRUNK3_VOLUME_SHA)
        for field, value in change.items():
            setattr(args, field, value)
        with (mock.patch.object(runpod, 'api') as api, mock.patch.object(runpod, 'volume_read') as volume):
            try:
                runpod.run(args, 'mock-secret')
            except ValueError:
                pass
            else:
                raise AssertionError('invalid TRUNK-GPU-3 launch admitted')
            assert not volume.called and not api.called


if __name__ == '__main__':
    for scenario in ('normal', 'lost_create', 'rejected', 'failed_result', 'excess_rate',
                     'volume', 'different_mount', 'different_region', 'trunk3'):
        check(scenario)
        print(scenario, 'PASS')
    trunk3_invalid()
    print('trunk3 invalid source/volume/attempt rejected PASS')
    good = gzip.compress(b'receipt')
    digest = hashlib.sha256(good).hexdigest()
    runpod.verify_receipt(good, str(len(good)), digest)
    for payload, length, sha in ((good[:-2], str(len(good)), digest),
                                (good[:-2], str(len(good) - 2), hashlib.sha256(good[:-2]).hexdigest())):
        try:
            runpod.verify_receipt(payload, length, sha)
        except runpod.IncompleteReceipt:
            continue
        raise AssertionError('accepted truncated receipt')
    print('truncated transfer rejected PASS')
