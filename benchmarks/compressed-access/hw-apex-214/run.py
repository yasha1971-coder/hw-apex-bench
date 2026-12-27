#!/usr/bin/env python3
import hashlib,json,math,os,random,statistics as st,subprocess,sys,platform,time
from pathlib import Path
D=Path(sys.argv[1]); out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,x):p.write_text(json.dumps(x,indent=2)+'\n')
def run(cmd,env=None):return subprocess.check_output(list(map(str,cmd)),env=env,text=True,stderr=subprocess.STDOUT)
raw=out/'fixture';trace=out/'trace';rng=random.Random(702); blocks=[]
for i in range(24*16):
 text=b''.join(f'record {j%932:03d} segment {i%27:02d} value={rng.randrange(32768):05d}\n'.encode() for j in range(1250));blocks.append((text+rng.randbytes(65536))[:65536])
raw.write_bytes(b''.join(blocks));assert sha(raw)=='4e56a51f59dcef6111f6c649d3f00456337de532825096402f1d1548b305deb4'
rng=random.Random(702);off=[0,4094,16382,65534,raw.stat().st_size-4096];off +=[rng.randrange(raw.stat().st_size-4096+1) for _ in range(256-len(off))];trace.write_text('\n'.join(map(str,off))+'\n')
profiles=[('fast','oldfast','oldfast',3,3),('nightly-interactive','oldinteractive','oldfast',2,2),('adapter-interactive','oldinteractive','oldinteractive',2,2)]
meta={'host':platform.platform(),'cpu':Path('/proc/cpuinfo').read_text(),'affinity':sorted(os.sched_getaffinity(0)),'gcc':run(['gcc','--version']),'zstd':run(['pkg-config','--modversion','libzstd']),'fixture_sha256':sha(raw),'trace_sha256':sha(trace),'load_start':Path('/proc/loadavg').read_text()};save(out/'meta.json',meta)
rows=[]
for label,encoder,reader,level,header in profiles:
 for g in [4096,16384,65536]:
  row={'profile':label,'g':g,'header':header,'attempts':[]};rows.append(row);save(out/'results.json',rows)
  try:
   for key,e,l,rd in [('old',encoder,level,reader),('new','new',3 if header==3 else 12,'new')]:
    p=out/f'{label}-{g}-{key}.aet';env=os.environ.copy();env.update(ACEAPEX_BS=str(g),LIT_CHUNK='65536',FSE_CHUNK='4096');env={k:v for k,v in env.items() if k not in ('MIN_MATCH','AX_PROFILE','AX_TOK','AX_LIT','AX_ENC')};cmd=[D/e/'aceapex','c','--in',raw,'--out',p,'--threads',1,'--level',l];enc_log=run(cmd,env);check_cmd=[D/rd/'probe',raw,p,g,header,trace,'check'];row[key]={'encoder':e,'reader':rd,'level':l,'bytes':p.stat().st_size,'sha256':sha(p),'encode_log':enc_log,'check':run(check_cmd),'command':list(map(str,cmd))};save(out/'results.json',rows)
   if sys.argv[3]=='prepare':continue
   for attempt in range(3):
    receipt={'load_before':Path('/proc/loadavg').read_text()};row['attempts'].append(receipt)
    for key in ['old','new','new','old']:
     p=out/f'{label}-{g}-{key}.aet';rd=row[key]['reader'];ns=[[int(i) for i in s.split()] for s in run([D/rd/'probe',raw,p,g,header,trace,'time']).splitlines()];assert len(ns)==5 and all(len(b)==256 for b in ns);receipt.setdefault(key,[]).append(ns);save(out/'results.json',rows)
    p50=lambda a:st.median(st.median(b) for b in a);p99=lambda a:st.median(sorted(b)[math.ceil(len(b)*.99)-1] for b in a)
    old=[p50(a) for a in receipt['old']];new=[p50(a) for a in receipt['new']];aa=abs(old[0]-old[1])/st.mean(old);delta=st.median(new)/st.median(old)-1;receipt.update(aa=aa,delta=delta,old_p50_ns=st.median(old),new_p50_ns=st.median(new),old_p99_ns=st.median(p99(a) for a in receipt['old']),new_p99_ns=st.median(p99(a) for a in receipt['new']),load_after=Path('/proc/loadavg').read_text());row['verdict']='NO_VERDICT' if aa>.05 else ('FAIL' if delta>.03+aa else 'PASS');save(out/'results.json',rows)
    if aa<=.05:break
  except Exception as e:row['verdict']='FAIL';row['error']=str(e);row['error_output']=getattr(e,'output',None);save(out/'results.json',rows)
save(out/'results.json',rows)
