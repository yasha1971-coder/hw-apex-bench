#!/usr/bin/env python3
"""Same-host interactive archive/decoder cross matrix. Run under flock/taskset."""
import hashlib,json,math,os,random,statistics as st,subprocess,sys,platform
from pathlib import Path
D=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=False)
P=Path(__file__).resolve().parents[1]
versions={'v265':('ce6b6740c7aae8a01720d615ae024c181b7d52b6',2),'v2140':('8d74d7f8c355097a0e7148644970b9f1dddfbe17',12),'v293':('be80613352e517d4f01bd376efacb5e7fc588f9c',12),'v2100':('9681b80ba45bba50b370f42bfeece233b734c23a',12)}
sha=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,x):p.write_text(json.dumps(x,separators=(',',':'))+'\n')
def run(cmd,env=None):return subprocess.check_output(list(map(str,cmd)),env=env,text=True,stderr=subprocess.STDOUT)
def attempt_run(cmd,env=None):
 try:return {'ok':True,'output':run(cmd,env)}
 except subprocess.CalledProcessError as e:return {'ok':False,'exit':e.returncode,'output':e.output}
def stat(samples):
 assert len(samples)==5 and all(len(b)==256 for b in samples)
 return {'p50':st.median(st.median(b) for b in samples),'p99':st.median(sorted(b)[math.ceil(len(b)*.99)-1] for b in samples)}
raw=out/'fixture';trace=out/'trace';rng=random.Random(702);blocks=[]
for i in range(24*16):
 text=b''.join(f'record {j%932:03d} segment {i%27:02d} value={rng.randrange(32768):05d}\n'.encode() for j in range(1250));blocks.append((text+rng.randbytes(65536))[:65536])
raw.write_bytes(b''.join(blocks));assert sha(raw)=='4e56a51f59dcef6111f6c649d3f00456337de532825096402f1d1548b305deb4'
rng=random.Random(702);off=[0,4094,16382,65534,raw.stat().st_size-4096];off += [rng.randrange(raw.stat().st_size-4096+1) for _ in range(256-len(off))];trace.write_text('\n'.join(map(str,off))+'\n');assert trace.read_bytes()==(P/'raw/trace.txt').read_bytes()
meta={'host':platform.platform(),'cpu':Path('/proc/cpuinfo').read_text(),'affinity':sorted(os.sched_getaffinity(0)),'gcc':run(['gcc','--version']),'zstd':run(['pkg-config','--modversion','libzstd']),'fixture_sha256':sha(raw),'trace_sha256':sha(trace),'load_start':Path('/proc/loadavg').read_text(),'versions':{}}
assert len(meta['affinity'])==1
for v,(ref,level) in versions.items():
 assert run(['git','-C',D/v,'rev-parse','HEAD']).strip()==ref
 meta['versions'][v]={'ref':ref,'level':level,'version':run([D/v/'aceapex','--version']),'binary_sha256':{f:sha(D/v/f) for f in ['aceapex','decoder.o','probe']},'c_source_sha256':sha(D/v/'c/aceapex_decode.c'),'headers_sha256':{p.name:sha(p) for p in (D/v/'c').glob('*.h')}}
save(out/'meta.json',meta)
for old,new in [('v265','v2140'),('v293','v2100')]:
 for g in [4096,16384,65536]:
  row={'pair':[old,new],'g':g,'archives':{},'cells':{},'attempts':[]};file=out/f'{old}-{new}-{g}.json';save(file,row)
  for v in [old,new]:
   p=out/f'{v}-{g}.aet';env=os.environ.copy();env.update(ACEAPEX_BS=str(g),LIT_CHUNK='65536',FSE_CHUNK='4096');env={k:x for k,x in env.items() if k not in ('MIN_MATCH','AX_PROFILE','AX_TOK','AX_LIT','AX_ENC')};cmd=[D/v/'aceapex','c','--in',raw,'--out',p,'--threads',1,'--level',versions[v][1]];log=attempt_run(cmd,env);row['archives'][v]={'encode':log,'command':list(map(str,cmd)),'environment':{k:env[k] for k in ['ACEAPEX_BS','LIT_CHUNK','FSE_CHUNK']}}
   if log['ok']:
    row['archives'][v].update(bytes=p.stat().st_size,sha256=sha(p))
    if v in ['v265','v2140']:
     prev=json.loads((P/'raw'/f'adapter-interactive-{g}.json').read_text())['old' if v=='v265' else 'new'];row['archives'][v]['prior_sha_match']=prev['sha256']==sha(p);row['archives'][v]['prior_size_match']=prev['bytes']==p.stat().st_size
  ids=[(old,old),(new,old),(new,new),(old,new)]
  for e,d in ids:
   k=e+'/'+d;p=out/f'{e}-{g}.aet';check=attempt_run([D/d/'probe',raw,p,g,2,trace,'check']) if row['archives'][e]['encode']['ok'] else {'ok':False,'output':'archive encoding failed'};row['cells'][k]={'check':check,'whole_decodes':1 if check['ok'] else None,'untimed_region_count':raw.stat().st_size//g+256 if check['ok'] else None}
  save(file,row)
  if not any(c['check']['ok'] for c in row['cells'].values()):row['verdict']='NO_SUPPORTED_CELLS';save(file,row);continue
  for _ in range(3):
   a={'load_before':Path('/proc/loadavg').read_text(),'observations':{}};row['attempts'].append(a)
   for e,d in ids+ids[::-1]:
    k=e+'/'+d;c=row['cells'][k]
    if not c['check']['ok']:continue
    p=out/f'{e}-{g}.aet';r=attempt_run([D/d/'probe',raw,p,g,2,trace,'time']);obs={'ok':r['ok']}
    if r['ok']:
     ns=[[int(i) for i in s.split()] for s in r['output'].splitlines()];obs.update(ns=ns,**stat(ns),timed_exact_count=1280)
    else:obs['error']=r
    a['observations'].setdefault(k,[]).append(obs);save(file,row)
   a['summary']={};a['load_after']=Path('/proc/loadavg').read_text()
   for k,v in a['observations'].items():
    if len(v)!=2 or not all(i['ok'] for i in v):a['summary'][k]={'ok':False};continue
    x,y=[i['p50'] for i in v];aa=abs(x-y)/st.mean([x,y]);a['summary'][k]={'ok':True,'aa':aa,'p50':st.median([x,y]),'p99':st.median(i['p99'] for i in v)}
   a['accepted']=all(x['ok'] and x['aa']<=.05 for x in a['summary'].values())
   save(file,row)
   if a['accepted']:break
  row['verdict']='VALID' if a['accepted'] and len(a['summary'])==4 else ('PARTIAL' if a['accepted'] else 'NO_VERDICT')
  s=a['summary'];row['contrasts']={}
  for label,base,cand in [('decoder_on_old',old+'/'+old,old+'/'+new),('decoder_on_new',new+'/'+old,new+'/'+new),('archive_on_old',old+'/'+old,new+'/'+old),('archive_on_new',old+'/'+new,new+'/'+new),('diagonal',old+'/'+old,new+'/'+new)]:
   if not a['accepted'] or not all(s.get(k,{}).get('ok') for k in [base,cand]):row['contrasts'][label]={'status':'NO_VERDICT'};continue
   aa=max(s[base]['aa'],s[cand]['aa']);delta=s[cand]['p50']/s[base]['p50']-1;row['contrasts'][label]={'delta':delta,'noise':aa,'status':'SLOWER' if delta>.03+aa else ('FASTER' if delta<-(.03+aa) else 'WITHIN_GATE')}
  save(file,row)
meta['load_end']=Path('/proc/loadavg').read_text();save(out/'meta.json',meta)
