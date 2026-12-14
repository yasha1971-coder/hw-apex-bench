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
    with tempfile.TemporaryDirectory() as directory:
        args = SimpleNamespace(image=IMAGE, benchmark_sha='a' * 40, codec_sha='b' * 40,
                               owner='1-1', output=Path(directory))

        def api(key, method, route, expected, request=None):
            assert key == 'mock-secret' and method == 'POST' and route == '/pods'
            assert request['gpu']['count'] == 1 and request['gpu']['minVcpuCountPerGpu'] == 16
            assert request['env'].keys() == {'GPU_BENCH_RECEIPT_KEY'} and 'mock-secret' not in str(request)
            assert request['restarts'] == {'policy': 'NEVER', 'terminateOnExit': True}
            assert 'mounts' not in request and request['entrypoint'][2] == '150m'
            if case == 'lost_create':
                raise URLError('connection lost')
            if case == 'rejected':
                return 422, None
            return 201, {'id': 'mockpod', 'stopAt': request['stopAt'], 'restarts': request['restarts'],
                         'mounts': {}, 'cost': 99 if case == 'excess_rate' else 4.39}

        def download(_id, _token, _deadline, path):
            if case == 'failed_result':
                raise TimeoutError('no result')
            path.write_bytes(b'mock receipt')
            return 'receipt-sha'

        with (mock.patch.object(runpod, 'api', side_effect=api) as called,
              mock.patch.object(runpod, 'lookup', return_value='mockpod') as lookup,
              mock.patch.object(runpod, 'delete') as delete,
              mock.patch.object(runpod, 'download_result', side_effect=download) as receipt,
              mock.patch.object(runpod.time, 'sleep')):
            error = None
            try:
                runpod.run(args, 'mock-secret')
            except (RuntimeError, URLError, TimeoutError) as e:
                error = e
            assert called.call_count == 1 and (error is None) == (case == 'normal')
            assert lookup.called == (case == 'lost_create')
            assert delete.called == (case != 'rejected')
            assert receipt.called == (case in {'normal', 'failed_result'})
            record = json.loads((args.output / 'lifecycle.json').read_text())
            assert record['confirmed_deleted'] == delete.called
            assert bool(record['receipt_sha256']) == (case == 'normal')


if __name__ == '__main__':
    for scenario in ('normal', 'lost_create', 'rejected', 'failed_result', 'excess_rate'):
        check(scenario)
        print(scenario, 'PASS')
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
