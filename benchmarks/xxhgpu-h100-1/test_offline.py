"""Offline controller tests. No network or provider credential required."""
import base64
import gzip
import json
import re
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
import one
from budget import pod


def fixture(mode):
    calls = []
    live = []
    ok = mode in ('ok','cap','auto')
    def mock_api(key,method,route,expected,data=None):
        calls.append((method,route))
        if method=='GET' and route.startswith('/pods?'):
            return 200,dict(pods=[{'id':'other','name':'other'}] if mode=='busy' else live.copy())
        if method=='POST' and route=='/pods':
            if mode=='rejected':
                return 409,None
            assert data['gpu']['count']==1 and data['gpu']['id']==pod.GPU
            assert data['restarts']=={'policy':'NEVER','terminateOnExit':True}
            assert 'mounts' not in data and data['disk']==40
            assert '20m' in data['entrypoint'] and set(data['env'])=={'GPU_BENCH_RECEIPT_KEY'}
            live.append(dict(id='owned',name=data['name']))
            if mode=='response_loss':
                raise TimeoutError('simulated response loss')
            row = dict(data,id='owned',cost=4.39,createdAt=one.now().isoformat(),
                       restarts={} if mode=='restarts' else data['restarts'])
            if mode=='missing':
                del row['cost']
            if mode in ('high','cap','bad','null','nan','bool','zero'):
                row['cost'] = dict(high=4.90001,cap=4.90,bad='?',null=None,nan='NaN',bool=True,zero=0)[mode]
            return 201,row
        if method=='DELETE' and route=='/pods/owned':
            live.clear()
            return (404 if mode=='auto' else 204),None
        if method=='GET' and route=='/pods/owned' and not live:
            return 404,None
        raise AssertionError((method,route))
    def receipt(*args):
        calls.append(('receipt',''))
        if mode=='timeout':
            raise TimeoutError('fixture')
        return '0'*64
    with tempfile.TemporaryDirectory() as root:
        dest=Path(root)/'evidence'
        session=Path(root)/'session.json'
        with patch.object(pod,'api',mock_api),patch.object(pod,'download_result',receipt),patch.object(pod.time,'sleep',lambda dt:None):
            try:
                one.rent('offline','1234','a'*40,dest,session)
                one.collect(dest,session)
            except (TimeoutError,RuntimeError,ValueError):
                if ok:
                    raise
            else:
                assert ok
            finally:
                one.cleanup('offline',dest,session)
        assert not live
        posts=sum(t=='POST' for t,_ in calls)
        if mode=='busy':
            assert posts==0
            return
        assert posts==1
        r=json.loads((dest/'lifecycle.json').read_text())
        delta=(datetime.fromisoformat(r['stop_at'])-datetime.fromisoformat(r['requested_at'])).total_seconds()
        assert 0<delta<=23*60
        if mode=='rejected':
            assert r['rejected'] and not any(t=='DELETE' for t,_ in calls)
            return
        assert r['confirmed_deleted'] and r['remaining_matches']==0 and r['get_after_delete']==404
        assert sum(t=='DELETE' for t,_ in calls)==1 and calls[-2]==('GET','/pods/owned')
        assert (('receipt','') in calls)==(ok or mode=='timeout')
        if not ok and mode not in ('timeout','response_loss'):
            assert calls[calls.index(('POST','/pods'))+1]==('DELETE','/pods/owned')
        if ok:
            seconds=(datetime.fromisoformat(r['confirmed_at'])-datetime.fromisoformat(r['created_at'])).total_seconds()
            assert r['elapsed_seconds']==seconds
            assert abs(r['estimated_usd']-seconds*(r['rate_usd_h']+4/720)/3600)<1e-10
            assert r['estimated_usd']<2 and r['rate_usd_h']<=4.90


class Tests(unittest.TestCase):
    def test_controller(self):
        for mode in ('high','cap','missing','bad','null','nan','bool','zero','busy','restarts','timeout','response_loss','rejected','auto','ok'):
            with self.subTest(mode=mode):
                fixture(mode)
    def test_gate(self):
        env = dict(GITHUB_REPOSITORY=one.REPO,GITHUB_ACTOR=one.OWNER,GITHUB_TRIGGERING_ACTOR=one.OWNER,
                   GITHUB_REF=one.REF,GITHUB_EVENT_NAME='push',GITHUB_RUN_ATTEMPT='1',GITHUB_SHA='a'*40)
        event = dict(sender={'login':one.OWNER},ref=one.REF,before='0'*40,after='a'*40,created=True)
        self.assertTrue(one.authorized(env,event))
        for field in env:
            self.assertFalse(one.authorized({**env,field:'other'},event))
        for field in event:
            self.assertFalse(one.authorized(env,{**event,field:{}}))
    def test_pack(self):
        s=one.payload('fake','deadline','offline')['cmd'][0]
        parts=re.findall(r'echo ([a-zA-Z0-9+/=]+) \| base64',s)
        self.assertEqual(len(parts),3)
        for part,path in zip(parts,['worker.sh','receipt.py','../gpu-vram/serve_receipt.py']):
            self.assertEqual(gzip.decompress(base64.b64decode(part)),(one.HERE/path).read_bytes().replace(b'\r\n',b'\n'))
if __name__=='__main__':
    unittest.main()
