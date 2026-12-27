#!/usr/bin/env python3
"""Read-only structural audit for measured header-v2 tagged literal fixture archives.
Normalize new zstd checksum trailers/flags and associated stream lengths in RAM only.
This is not a decoder change or a timed run. Fails outside supported fixture layouts.
"""
import ctypes,ctypes.util,hashlib,json,struct,sys
from pathlib import Path
D=Path(sys.argv[1]);lib=ctypes.CDLL(ctypes.util.find_library('zstd'));lib.ZSTD_findFrameCompressedSize.argtypes=[ctypes.c_void_p,ctypes.c_size_t];lib.ZSTD_findFrameCompressedSize.restype=ctypes.c_size_t;lib.ZSTD_isError.argtypes=[ctypes.c_size_t];lib.ZSTD_isError.restype=ctypes.c_uint
u64=lambda s,o:struct.unpack_from('<Q',s,o)[0]
pack=lambda a:struct.pack('<'+'Q'*len(a),*a)
sha=lambda b:hashlib.sha256(b).hexdigest()
def normalize(b):
 assert b[:8]==b'ACEPX2\0\0' and struct.unpack_from('<I',b,8)[0]==2
 _,_,n=struct.unpack_from('<QII',b,12);sizes=struct.unpack_from('<4Q',b,36);o=68+64*n;head=bytearray(b[:o]);streams=[];stats=[]
 for i,sz in enumerate(sizes):
  s=b[o:o+sz];o+=sz;h=u64(s,0);tagged=i==0 and h>>60==7
  if i==0:assert tagged;raw=h&((1<<60)-1);chunk=u64(s,8);start=16
  else:raw=h&((1<<48)-1);chunk=((h>>48)&32767)*4096;assert chunk;start=8
  count=(raw+chunk-1)//chunk;tab=[u64(s,start+8*j) for j in range(count)];q=start+8*count;body=[];newtab=[];counts={'stream':['lit','off','len','cmd'][i],'zstd':0,'checked':0,'raw_or_rans':0}
  for j,e in enumerate(tab):
   if tagged:l=e;isframe=True;offset=1
   elif e>>63:l=min(chunk,raw-j*chunk);isframe=False;offset=0
   else:l=e&((1<<48)-1);isframe=not bool((e>>62)&1);offset=0
   x=s[q:q+l];q+=l;assert len(x)==l
   if isframe:
    if tagged:assert x[0]==0
    frame=x[offset:];assert frame[:4]==bytes.fromhex('28b52ffd');nsize=lib.ZSTD_findFrameCompressedSize(frame,len(frame));assert not lib.ZSTD_isError(nsize) and nsize==len(frame)
    counts['zstd']+=1
    if frame[4]&4:
     counts['checked']+=1;x=x[:offset+4]+bytes([frame[4]&~4])+frame[5:-4];e-=4
     z=x[offset:];assert lib.ZSTD_findFrameCompressedSize(z,len(z))==len(z)
   else:counts['raw_or_rans']+=1
   newtab.append(e);body.append(x)
  assert q==len(s);ss=s[:start]+pack(newtab)+b''.join(body);streams.append(ss);stats.append(counts)
 assert o==len(b);struct.pack_into('<4Q',head,36,*(len(s) for s in streams));return bytes(head)+b''.join(streams),stats
rows=[]
for g in [4096,16384,65536]:
 old=(D/f'v265-{g}.aet').read_bytes();new=(D/f'v2140-{g}.aet').read_bytes();midold=(D/f'v293-{g}.aet').read_bytes();midnew=(D/f'v2100-{g}.aet').read_bytes();assert old==midold and new==midnew
 oldnorm,oldstats=normalize(old);newnorm,newstats=normalize(new);assert oldnorm==old and newnorm==old;counts=sum(x['checked'] for x in newstats);assert len(new)-len(old)==4*counts
 rows.append({'g':g,'old_sha256':sha(old),'new_sha256':sha(new),'normalized_new_sha256':sha(newnorm),'old_bytes':len(old),'new_bytes':len(new),'removed_checksummed_frames':counts,'old_streams':oldstats,'new_streams':newstats,'normalized_new_equals_old':True})
print(json.dumps(rows,indent=2))
