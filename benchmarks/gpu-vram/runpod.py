#!/usr/bin/env python3
"""Run the pinned benchmark once on a bounded, ephemeral Runpod H100."""

import argparse
import hashlib
import json
import math
import os
import re
import secrets
import shlex
import signal
import time
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, Request, build_opener


API = 'https://api.runpod.io/v2'
GPU = 'NVIDIA H100 80GB HBM3'
POD_PORT = 8765
MAX_RECEIPT = 32 * 1024 * 1024
MAX_UNPACKED = 64 * 1024 * 1024
MAX_RATE = 4.39
NATIVE_STOP_MINUTES = 165
WORKER_TIMEOUT_MINUTES = 150
RECEIPT_TIMEOUT_MINUTES = 156
TRUNK3_BUDGET_USD = 15.0
TRUNK3_CODEC_SHA = '90f1879e90b5d2d46bc6076fc5f1bd6037d92878'
TRUNK3_VOLUME_SHA = '07e50d6639a1004fe29fba248e4acf26c6f41c334bb897719fd894c807321130'
LIFECYCLE = {'policy': 'NEVER', 'terminateOnExit': True}
VOLUME_REGION = 'EUR-IS-3'
VOLUME_PATH = '/workspace'


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


class IncompleteReceipt(ValueError):
    """The proxy did not deliver a complete copy of the pod's archive."""


def verify_receipt(payload, length, digest):
    if length != str(len(payload)) or digest != hashlib.sha256(payload).hexdigest():
        raise IncompleteReceipt('receipt length or SHA-256 differs from the pod response')
    archive = zlib.decompressobj(16 + zlib.MAX_WBITS)
    try:
        data = archive.decompress(payload, MAX_UNPACKED + 1)
    except zlib.error as exception:
        raise IncompleteReceipt('receipt gzip integrity failed') from exception
    if not archive.eof or archive.unused_data or len(data) > MAX_UNPACKED:
        raise IncompleteReceipt('receipt gzip stream is incomplete or oversized')


def fetch(url, method='GET', data=None, key=None, limit=MAX_RECEIPT, receipt=False):
    headers = {'Accept': 'application/json' if key else 'application/octet-stream',
               'User-Agent': 'hw-apex-bench-gpu/1'}
    if key:
        headers['Authorization'] = f'Bearer {key}'
    if data is not None:
        headers['Content-Type'] = 'application/json'
        data = json.dumps(data).encode()
    request = Request(url, data=data, headers=headers, method=method)
    try:
        with build_opener(NoRedirect()).open(request, timeout=25) as response:
            payload = response.read(limit + 1)
            if len(payload) > limit:
                raise ValueError('response exceeds the receipt size limit')
            if receipt and response.status == 200:
                verify_receipt(payload, response.headers.get('Content-Length'), response.headers.get('X-Receipt-SHA256'))
            return response.status, payload
    except HTTPError as e:
        # Response payloads and URLs can contain the receipt credential.
        return e.code, b''


def api(key, method, route, expected, data=None):
    status, payload = fetch(API + route, method, data, key)
    if status not in expected:
        raise RuntimeError(f'Runpod {method} returned HTTP {status}')
    try:
        return status, json.loads(payload) if payload else None
    except (ValueError, UnicodeDecodeError) as exc:
        raise RuntimeError(f'Runpod {method} returned HTTP {status} with an invalid JSON body') from exc


def create_request(name, image, benchmark_sha, codec_sha, receipt_key, stop_at, volume_id=None, worker_name='gpu-vram'):
    if not re.fullmatch(r'nvidia/cuda:[\w.-]+@sha256:[0-9a-f]{64}', image):
        raise ValueError('CUDA image must be pinned by digest')
    if not all(re.fullmatch(r'[0-9a-f]{40}', sha) for sha in (benchmark_sha, codec_sha)):
        raise ValueError('full source commits are required')
    source = f'https://codeload.github.com/yasha1971-coder/hw-apex-bench/tar.gz/{benchmark_sha}'
    if worker_name not in {'gpu-vram', 'trunk-gpu', 'trunk-gpu-3'}:
        raise ValueError('unsupported benchmark worker')
    if worker_name == 'trunk-gpu-3' and (codec_sha != TRUNK3_CODEC_SHA or not volume_id):
        raise ValueError('TRUNK-GPU-3 requires its exact source and existing input volume')
    worker = shlex.join(['bash', '-e', f'code/benchmarks/{worker_name}/worker.sh', codec_sha, benchmark_sha])
    shell = ('unset RUNPOD_API_KEY; cd /root; mkdir code; '
             'apt-get update -qq; apt-get install -y -qq ca-certificates curl; '
             f'curl -fsSL --retry 3 --max-time 300 {shlex.quote(source)} '
             '| tar -xz -C code --strip-components=1; '
             f'exec {worker}')
    request = {
        'name': name, 'image': image, 'cloud': 'SECURE', 'disk': 55,
        'gpu': {'id': GPU, 'count': 1, 'minVcpuCountPerGpu': 16, 'minRamPerGpu': 48},
        'ports': [f'{POD_PORT}/http'], 'stopAt': stop_at, 'restarts': LIFECYCLE,
        'entrypoint': ['timeout', '--kill-after=30s', f'{WORKER_TIMEOUT_MINUTES}m', 'bash', '-euo', 'pipefail', '-c'],
        'cmd': [shell], 'env': {'GPU_BENCH_RECEIPT_KEY': receipt_key},
    }
    if volume_id:
        request['dataCenterIds'] = [VOLUME_REGION]
        request['mounts'] = {'network': [{'volumeId': volume_id, 'path': VOLUME_PATH}]}
        request['env']['GPU_BENCH_VOLUME_RUN'] = name
    return request


def check_created(pod, stop_at, expected_mounts):
    returned_deadline = datetime.fromisoformat(pod['stopAt'])
    if returned_deadline != datetime.fromisoformat(stop_at):
        raise RuntimeError('Runpod did not confirm the requested stop time')
    restarts = pod['restarts']
    if any(restarts.get(key) != value for key, value in LIFECYCLE.items()):
        raise RuntimeError('Runpod did not confirm termination on container exit')
    mounts = {kind: mounts for kind, mounts in (pod.get('mounts') or {}).items() if mounts}
    if mounts != expected_mounts:
        raise RuntimeError('Runpod returned a different storage configuration')
    if expected_mounts and pod.get('dataCenterId') != VOLUME_REGION:
        raise RuntimeError('Runpod placed the volume-backed pod in a different data center')
    rate = float(pod['cost'])
    if not 0 < rate <= MAX_RATE:
        raise RuntimeError('provisioned H100 rate exceeds the registered ceiling')
    return rate


def pod_route(pod_id):
    if not re.fullmatch(r'[a-z0-9]+', pod_id):
        raise ValueError('invalid pod ID')
    return f'/pods/{pod_id}'


def delete(key, pod_id):
    route = pod_route(pod_id)
    for attempt in range(5):
        try:
            status, _ = api(key, 'DELETE', route, {200, 202, 204, 404, 409})
            if status == 404:
                return
            time.sleep(2 + attempt)
            status, _ = api(key, 'GET', route, {200, 404})
            if status == 404:
                return
        except (URLError, TimeoutError, RuntimeError):
            time.sleep(2 + attempt)
    raise RuntimeError('pod deletion unverified; native deadline remains armed')


def lookup(key, name):
    matched = [p for p in owned_pods(key) if p.get('name') == name]
    if len(matched) > 1:
        raise RuntimeError('multiple pods unexpectedly match the unique run name')
    return matched[0]['id'] if matched else None


def inventory(key, path, collection):
    route = path + '?limit=1000'
    cursors = set()
    while True:
        _, response = api(key, 'GET', route, {200})
        if not isinstance(response, dict) or not isinstance(response.get(collection), list):
            raise RuntimeError('Runpod returned an invalid v2 inventory shape')
        yield from response[collection]
        pagination = response.get('pagination') or {}
        if not pagination.get('hasNextPage'):
            break
        cursor = pagination.get('nextCursor')
        if not cursor or cursor in cursors:
            raise RuntimeError('Runpod returned an invalid v2 inventory cursor')
        cursors.add(cursor)
        route = path + '?limit=1000&cursor=' + quote(cursor, safe='')


def owned_pods(key):
    return inventory(key, '/pods', 'pods')


def volume_read(key, volume_digest):
    path = '/network-volumes'
    matches = [volume for volume in inventory(key, path, 'networkVolumes')
               if hashlib.sha256(volume['id'].encode()).hexdigest() == volume_digest]
    if len(matches) != 1:
        raise RuntimeError('designated network volume not visible to the Runpod key')
    identifier = matches[0]['id']
    status, volume = api(key, 'GET', path + '/' + quote(identifier, safe=''), {200, 401, 403, 404})
    if status != 200:
        raise RuntimeError(f'designated network volume GET failed (HTTP {status}, scope volumes:read)')
    if volume.get('id') != identifier or volume.get('dataCenter') != VOLUME_REGION:
        raise RuntimeError('Runpod returned different designated volume or data center')
    print(f'Designated Runpod network volume GET HTTP 200; {VOLUME_REGION} verified.', flush=True)
    return identifier


def inspect(key, owner):
    prefix = f'hw-gpu-vram-{owner}-'
    matches = [p for p in owned_pods(key)
               if isinstance(p.get('name'), str) and p['name'].startswith(prefix)]
    print(json.dumps({'owner': owner, 'v2_inventory_accessible': True,
                      'matching_pods': [{
                          'status': p.get('status'), 'created_at': p.get('createdAt'),
                          'deadline_set': p.get('stopAt') is not None,
                          'ephemeral': not any((p.get('mounts') or {}).values()),
                      } for p in matches]}), flush=True)


def download_result(pod_id, receipt_key, deadline, out):
    pod_route(pod_id)
    endpoint = f'https://{pod_id}-{POD_PORT}.proxy.runpod.net/{receipt_key}'
    while time.monotonic() < deadline:
        try:
            status, payload = fetch(endpoint, receipt=True)
        except IncompleteReceipt:
            print('Receipt was incomplete. Requesting another copy before deleting the pod.', flush=True)
            status = 503
        except (URLError, TimeoutError):
            status = 503
        if status == 200:
            out.write_bytes(payload)
            return hashlib.sha256(payload).hexdigest()
        if status not in {404, 425, 502, 503, 504, 520, 521, 522, 523, 524}:
            raise RuntimeError(f'receipt endpoint returned HTTP {status}')
        time.sleep(10)
    raise TimeoutError('pod did not supply its receipt before the deadline')


def run(args, key):
    worker_name = getattr(args, 'worker', 'gpu-vram')
    if worker_name == 'trunk-gpu-3':
        if (args.volume_id_sha256 != TRUNK3_VOLUME_SHA or args.codec_sha != TRUNK3_CODEC_SHA or
                not args.owner.endswith('-1') or MAX_RATE * NATIVE_STOP_MINUTES / 60 > TRUNK3_BUDGET_USD):
            raise ValueError('TRUNK-GPU-3 source, volume, attempt or budget differs')
    volume_id = volume_read(key, args.volume_id_sha256) if args.volume_id_sha256 else None
    start = datetime.now(timezone.utc)
    stop_at = (start + timedelta(minutes=NATIVE_STOP_MINUTES)).isoformat(timespec='seconds')
    deadline = time.monotonic() + RECEIPT_TIMEOUT_MINUTES * 60
    name = f'hw-gpu-vram-{args.owner}-{secrets.token_hex(5)}'
    receipt_key = secrets.token_urlsafe(32)
    request = create_request(name, args.image, args.benchmark_sha, args.codec_sha, receipt_key, stop_at, volume_id, worker_name)
    pod_id = None
    ownership_uncertain = False
    confirmed_deleted = False
    rate = reported_rate = digest = None
    stage = 'create'
    try:
        ownership_uncertain = True
        status, pod = api(key, 'POST', '/pods', {201, 400, 401, 402, 403, 409, 422, 429}, request)
        if status != 201:
            ownership_uncertain = False
            raise RuntimeError(f'pod creation rejected (HTTP {status})')
        if not isinstance(pod, dict) or not isinstance(pod.get('id'), str):
            raise RuntimeError('Runpod responded HTTP 201 without a pod ID')
        pod_id = pod['id']
        print('Runpod created the requested pod; validating its lifecycle.', flush=True)
        stage = 'confirm_lifecycle'
        if worker_name == 'trunk-gpu-3':
            try:
                candidate_rate = float(pod['cost'])
                if math.isfinite(candidate_rate) and candidate_rate > 0:
                    reported_rate = candidate_rate
            except (TypeError, ValueError, KeyError):
                pass
        rate = check_created(pod, stop_at, request.get('mounts', {}))
        print(f'H100 provisioned at ${rate:.2f}/h, native stop at {stop_at}', flush=True)
        stage = 'fetch_receipt'
        digest = download_result(pod_id, receipt_key, deadline, args.output / 'receipt.tar.gz')
        stage = 'complete'
    finally:
        try:
            if not pod_id and ownership_uncertain:
                for delay in (0, 3, 10):
                    time.sleep(delay)
                    pod_id = lookup(key, name)
                    if pod_id:
                        break
            if pod_id:
                delete(key, pod_id)
                confirmed_deleted = True
                print('Runpod confirmed pod absent; no persistent disk requested.', flush=True)
        finally:
            teardown = datetime.now(timezone.utc)
            elapsed = (teardown - start).total_seconds()
            record = {
                'requested_at': start.isoformat(), 'native_stop_at': stop_at,
                'controller_finished_at': teardown.isoformat(), 'compute_rate_usd_h': rate,
                'controller_elapsed_s': elapsed, 'receipt_sha256': digest,
                'confirmed_deleted': confirmed_deleted, 'persistent_storage_requested': bool(volume_id),
                'network_volume_region': VOLUME_REGION if volume_id else None,
                'volume_receipt_directory': name if volume_id else None,
                'last_stage': stage, 'owner': args.owner,
                'compute_cost_upper_estimate_usd': rate * elapsed / 3600 if rate else None,
            }
            if worker_name == 'trunk-gpu-3':
                record.update(worker=worker_name, codec_sha=args.codec_sha,
                              authorized_budget_usd=TRUNK3_BUDGET_USD,
                              native_compute_ceiling_usd=MAX_RATE * NATIVE_STOP_MINUTES / 60,
                              reported_compute_rate_usd_h=reported_rate,
                              reported_compute_cost_upper_estimate_usd=(reported_rate * elapsed / 3600 if reported_rate else None))
            (args.output / 'lifecycle.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')


def interrupted(_signum, _frame):
    raise KeyboardInterrupt('controller interrupted')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image')
    parser.add_argument('--benchmark-sha')
    parser.add_argument('--codec-sha')
    parser.add_argument('--owner', help='GitHub run ID and attempt')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--worker', choices=('gpu-vram', 'trunk-gpu', 'trunk-gpu-3'), default='gpu-vram')
    parser.add_argument('--inspect', metavar='RUN_ID-ATTEMPT', help='read-only inventory for one benchmark run')
    parser.add_argument('--volume-id-sha256', help='select an existing network volume by its hashed ID')
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9]+-[0-9]+', args.inspect or args.owner or ''):
        parser.error('supply --inspect or --owner in RUN_ID-RUN_ATTEMPT form')
    if args.volume_id_sha256 and not re.fullmatch(r'[a-f0-9]{64}', args.volume_id_sha256):
        parser.error('--volume-id-sha256 takes a full SHA-256 digest')
    configured = os.environ.pop('RUNPOD_API_KEY', '')
    key = configured.strip()
    if not key:
        parser.error('set RUNPOD_API_KEY in GitHub Actions Secrets')
    if any(char.isspace() for char in key):
        parser.error('RUNPOD_API_KEY contains internal whitespace')
    if args.inspect and configured != key:
        print('Runpod credential contained surrounding whitespace; stripped before the request.', flush=True)
    signal.signal(signal.SIGTERM, interrupted)
    try:
        if args.inspect:
            inspect(key, args.inspect)
            if args.volume_id_sha256:
                volume_read(key, args.volume_id_sha256)
        else:
            if not all((args.image, args.benchmark_sha, args.codec_sha, args.output)):
                parser.error('a launch requires --image, --benchmark-sha, --codec-sha and --output')
            args.output.mkdir(parents=True, exist_ok=False)
            run(args, key)
    except RuntimeError as e:
        parser.exit(1, f'{e}\n')
    except URLError as e:
        parser.exit(1, f'Runpod connection failed: {type(e.reason).__name__}, errno {getattr(e.reason, "errno", None)}\n')
    except (TimeoutError, ValueError, KeyError) as e:
        field = f' ({e.args[0]})' if isinstance(e, KeyError) and e.args[0] in {'stopAt', 'restarts', 'cost'} else ''
        parser.exit(1, f'GPU run or receipt validation failed: {type(e).__name__}{field}\n')


if __name__ == '__main__':
    main()
