"""One owner branch-creation push. Only rent and delete have Runpod credentials."""
import base64, gzip, hashlib, json, os, re, secrets, signal, sys, time
from datetime import datetime, timezone, timedelta
from pathlib import Path
import budget
from budget import pod

HERE=Path(__file__).resolve().parent
CODEC='aa8129d41609d1be4b6037124aa957f68e48554f'
IMAGE='nvidia/cuda:12.6.3-devel-ubuntu24.04@sha256:392c0df7b577ecae17a17f6ba7f2009c217bb4422f8431c053ae9af61a8c148a'

def payload(name, stop_at, receipt):
    # Package only reviewed scripts at this workflow revision. No repository checkout on the GPU pod.
    shell=['unset RUNPOD_API_KEY','cd /root','mkdir -p code/xxhgpu code/gpu-vram']
    for src,out in [(HERE/'worker.sh','xxhgpu/worker.sh'),(HERE/'receipt.py','xxhgpu/receipt.py'),
                    (HERE.parent/'gpu-vram/serve_receipt.py','gpu-vram/serve_receipt.py')]:
        code=src.read_bytes().replace(b'\r\n',b'\n')
        blob=base64.b64encode(gzip.compress(code,mtime=0)).decode('ascii')
        shell.append(f"echo {blob} | base64 -d | gzip -dc >code/{out}")
        shell.append(f"echo '{hashlib.sha256(code).hexdigest()}  code/{out}' | sha256sum -c")
    shell.append('exec bash code/xxhgpu/worker.sh run')
    return {'name':name,'cloud':'SECURE','image':IMAGE,'disk':budget.DISK_GB,
            'gpu':{'id':pod.GPU,'count':1,'minVcpuCountPerGpu':16,'minRamPerGpu':48},
            'ports':[f'{pod.POD_PORT}/http'],'stopAt':stop_at,'restarts':{'policy':'NEVER','terminateOnExit':True},
            'entrypoint':['timeout','--kill-after=15s','20m','bash','-euo','pipefail','-c'],
            'cmd':['; '.join(shell)],'env':{'GPU_BENCH_RECEIPT_KEY':receipt}}

OWNER = 'yasha1971-coder'
REPO = OWNER+'/hw-apex-bench'
REF = 'refs/heads/codex/xxhgpu-h100-1-exec'


def authorized(env, event):
    return (env.get('GITHUB_REPOSITORY') == REPO and env.get('GITHUB_ACTOR') == OWNER
            and env.get('GITHUB_TRIGGERING_ACTOR') == OWNER and env.get('GITHUB_REF') == REF
            and env.get('GITHUB_EVENT_NAME') == 'push' and env.get('GITHUB_RUN_ATTEMPT') == '1'
            and event.get('created') is True and event.get('before') == '0'*40
            and event.get('sender',{}).get('login') == OWNER and event.get('ref') == REF
            and event.get('after') == env.get('GITHUB_SHA'))


def now():
    return datetime.now(timezone.utc)


def timestamp(value):
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        raise ValueError('UTC offset missing')
    return dt


def write(path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,indent=2)+'\n')
    tmp.replace(path)


def finish(key,state,record,folder):
    """Also used immediately inside the rent step on a rejected hourly rate."""
    if record.get('confirmed_deleted') and record.get('remaining_matches') == 0:
        return
    pid = state.get('id')
    if not pid and record.get('post_count') and not record.get('rejected'):
        for delay in (0,3,10):
            time.sleep(delay)
            pid = pod.lookup(key,state['name'])
            if pid:
                break
        if not pid:
            raise RuntimeError('No confirmed id after lost POST, no retry permitted')
    if not pid:
        return
    route = pod.pod_route(pid)
    pod.delete(key,pid)
    status,_ = pod.api(key,'GET',route,{404})
    if status != 404:
        raise RuntimeError('pod still present')
    end = now()
    record.update(confirmed_deleted=True, get_after_delete=status,
                  confirmed_at=end.isoformat(), id_sha256=hashlib.sha256(pid.encode()).hexdigest())
    start = timestamp(record.get('created_at',record['requested_at']))
    elapsed = (end - start).total_seconds()
    record.update(elapsed_seconds=elapsed, disk_usd_h=budget.DISK_HOURLY,
                  disk_gb=budget.DISK_GB, month_days=30, calculation='estimated')
    if elapsed >= 0 and record.get('rate_usd_h'):
        record['compute_usd'] = record['rate_usd_h']*elapsed/3600
        record['disk_usd'] = budget.DISK_HOURLY*elapsed/3600
        record['estimated_usd'] = record['compute_usd'] + record['disk_usd']
    life = folder/'lifecycle.json'
    write(life,record)
    matches = [p for p in pod.owned_pods(key) if p.get('name') == state['name'] or p.get('id') == pid]
    record['remaining_matches'] = len(matches)
    write(life,record)
    if matches:
        raise RuntimeError('inventory disagrees with deletion')


def rent(key,run_id,sha,folder,session):
    if not re.fullmatch('[0-9]+',run_id) or not re.fullmatch('[0-9a-f]{40}',sha):
        raise ValueError('bad run identity')
    folder.mkdir()
    if session.exists():
        raise ValueError('single allocation only')
    budget.check(key)
    pod.MAX_RATE = budget.MAX_HOURLY
    start = now()
    limit = (start+timedelta(minutes=budget.DEADLINE)).isoformat(timespec='seconds')
    name = f'hw-xxhgpu-{run_id}-{secrets.token_hex(5)}'
    token = secrets.token_urlsafe(32)
    request = payload(name,limit,token)
    record = dict(owner=run_id,benchmark=sha,codec=CODEC,requested_at=start.isoformat(),stop_at=limit,
                  maximum_usd=budget.BUDGET,confirmed_deleted=False,post_count=1,stage='request')
    state = dict(name=name,token=token)
    life = folder/'lifecycle.json'
    write(session,state)
    write(life,record)
    try:
        status,row = pod.api(key,'POST','/pods',{200,201,400,401,402,403,409,422,429},request)
        record['http'] = status
        if status not in (200,201):
            record['rejected'] = True
            raise RuntimeError(f'provider rejected creation: HTTP {status}')
        if not isinstance(row,dict) or not isinstance(row.get('id'),str):
            raise ValueError('missing pod identifier')
        pid = row['id']
        pod.pod_route(pid)
        state['id'] = pid
        record.update(stage='price',id_sha256=hashlib.sha256(pid.encode()).hexdigest())
        if row.get('createdAt'):
            record['created_at'] = timestamp(row['createdAt']).isoformat()
        rate = budget.price(row)
        record['rate_usd_h'] = rate
        if rate > budget.MAX_HOURLY:
            raise ValueError('over price cap')
        record['stage'] = 'lifecycle'
        pod.check_created(row,limit,{})
        if 'created_at' not in record or row.get('disk') != budget.DISK_GB:
            raise ValueError('creation time or ephemeral disk not confirmed')
        gpu = row.get('gpu')
        if isinstance(gpu,dict) and (gpu.get('count',1)!=1 or gpu.get('id',pod.GPU)!=pod.GPU):
            raise ValueError('GPU mismatch')
        record.update(stage='worker',confirmed_stop_at=True,terminate_on_exit=True)
        write(session,state)
        write(life,record)
    except BaseException:
        try:
            finish(key,state,record,folder)
        finally:
            write(life,record)
        raise


def collect(folder,session):
    # This step sees only a random, per-run receipt token. Never execute pod output.
    state = json.loads(session.read_text())
    life = folder/'lifecycle.json'
    record = json.loads(life.read_text())
    if record['stage'] != 'worker' or record.get('confirmed_deleted'):
        raise ValueError('no approved allocation')
    time_left = (timestamp(record['stop_at'])-now()).total_seconds()-120
    record['receipt_sha256'] = pod.download_result(state['id'],state['token'],
                                                   time.monotonic()+time_left,folder/'receipt.tar.gz')
    record['stage'] = 'received'
    write(life,record)


def cleanup(key,folder,session):
    if session.exists():
        finish(key,json.loads(session.read_text()),json.loads((folder/'lifecycle.json').read_text()),folder)


if __name__ == '__main__':
    os.umask(0o077)
    env = os.environ
    if not authorized(env,json.loads(Path(env['GITHUB_EVENT_PATH']).read_bytes())):
        raise SystemExit('not the authorized launch')
    signal.signal(signal.SIGTERM,pod.interrupted)
    folder = Path('trunk-gpu-3-private/runpod')
    session = Path(env['RUNNER_TEMP'])/'xxhgpu-session.json'
    mode, = sys.argv[1:]
    if mode == 'rent':
        rent(env.pop('RUNPOD_API_KEY').strip(),env['GITHUB_RUN_ID'],env['GITHUB_SHA'],folder,session)
    elif mode == 'collect' and 'RUNPOD_API_KEY' not in env:
        collect(folder,session)
    elif mode == 'delete':
        cleanup(env.pop('RUNPOD_API_KEY').strip(),folder,session)
    else:
        raise SystemExit('invalid phase')
