#!/usr/bin/env python3
"""Real CUDA executable up to its pre-device trailer gate. CPU controls are separate."""
import hashlib
from pathlib import Path
import struct
import subprocess as sp

def require(x, message):
    if not x:
        raise SystemExit(message)

src = Path("ace/scripts/gpu_bsum_test.cu").read_bytes()
require(hashlib.sha256(src).hexdigest()=="6c5349d37d346354f84a4cd37ffa2a88c53e3655375a6ee50f5113d9f0e4f026","unexpected source")
lines=src.decode().splitlines()
loop, = [l.split("//",1)[0].strip() for l in lines if 'printf("warm-up ' in l]
clock, = [l for l in lines if l.startswith("static double now_ms()")]
print("Exact warm-up body SHA256", hashlib.sha256(loop.encode()).hexdigest(), flush=True)
for input_name, raw in (("chr1","chr1.fa"),("silesia","silesia.tar")):
    for mode in ("ra-gpu","ra"):
        path=Path(f"{input_name}.{mode}.aet")
        with path.open("rb") as f:
            h=f.read(68)
            bs,nb=struct.unpack_from("<II",h,20)
            pos=68+64*nb+sum(struct.unpack_from("<QQQQ",h,36))
            require(bs==65536 and nb==(Path(raw).stat().st_size+bs-1)//bs,"blocks")
            require(pos+24+8*nb==path.stat().st_size,"trailer size")
            f.seek(pos)
            require(f.read(16)==struct.pack("<8sII",b"AXBSUM01",nb,0),"trailer fields")
            f.seek(0)
            Path("cut.aet").write_bytes(f.read(pos))
        d=sp.run(["./t","cut.aet",raw,"3"],stdout=sp.PIPE,stderr=sp.STDOUT,timeout=40)
        require(d.returncode==1 and d.stdout==b"the archive has no trailer\nBSUMGPU\tfail\n",repr((d.returncode,d.stdout[:400])))
        print(f"CUDA_BINARY_BEFORE_DEVICE {path} bs={bs} nb={nb} cut={pos} rc=1 {d.stdout!r}",flush=True)

# Exercise the exact clock and loop on a real single-thread CPU decode. Also inject
# deterministic call durations to independently test both sides of the OR.
helper = r"""
#include "aceapex.h"
#include "ax_xxh3.h"
#include "ax_bsum.h"
#include <vector>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <algorithm>
using B=std::vector<uint8_t>;
void check(bool v){ if(!v){ fprintf(stderr, "CPU gate failed\n"); exit(3); } }
B rd(const char *p){FILE *f=fopen(p,"rb");check(f!=nullptr);fseek(f,0,SEEK_END); B b(ftell(f));rewind(f);
check(fread(b.data(),1,b.size(),f)==b.size());fclose(f);return b;}
@CLOCK@
int main(int argc,char **argv){
 check(argc==4);
 B a=rd(argv[1]); const B x=rd(argv[2]);
 const size_t bs=axbs_rd(a.data()+20,4), nb=axbs_rd(a.data()+24,4);
 const size_t e=a.size()-axbs_size(nb);
 B h(a.begin(),a.begin()+68);
 h.insert(h.end(),a.begin()+e,a.end()-8);
 auto reseal=[&]{return axh_host(h.data(),h.size());};
 uint8_t *digest=a.data()+e+16;
 uint8_t *end=a.data()+a.size()-8;
 const uint64_t expected=axbs_rd(end,8);check(reseal()==expected);
 for(size_t i=0;i<nb;i++){
    size_t off=i*bs;
    check(axh_host(x.data()+off,std::min(bs,x.size()-off))==axbs_digest(digest,i));
 }
 for(size_t b: {size_t(0),nb/2,nb-1}){
    const size_t off=b*bs;
    uint8_t y[100];
    auto region=[&](size_t o){return aceapex_decompress_region(a.data(),a.size(),y,100,o,100);};
    check(region(off)==100 && memcmp(y,x.data()+off,100)==0);
    digest[b*8]^=1; h[68+16+b*8]^=1;
    axbs_wr(end,reseal(),8); check(axbs_rd(end,8)!=expected);
    check(region(off)==ACEAPEX_ERR_DATA);
    const size_t good=off?0:(nb-1)*bs;
    check(region(good)==100 && !memcmp(y,x.data()+good,100));
    digest[b*8]^=1;h[68+16+b*8]^=1;axbs_wr(end,expected,8);
 }
 printf("CPU_REGION %s digests=%zu seal=OK clean=3/3 bad_resealed=3/3 ERR_DATA=%d other_block=3/3\n",argv[1],nb,ACEAPEX_ERR_DATA);
 if(atoi(argv[3])==0)return 0;
 int P=1;
 for(int step: {2,50,80}){
    int calls=0;
    auto now_ms=[&](){return double(calls*step);};
    auto whole=[&](int p,int f){check(p==1&&f==0);calls++;return 0;};
    printf("VIRTUAL_CLOCK step=%d ms ",step);
    @LOOP@
    check(calls==std::max(20,(1000+step-1)/step));
 }
 B out(x.size());
 int calls=0;
 auto whole=[&](int p,int f){check(p==1&&f==0);calls++;
   check(aceapex_decompress(a.data(),a.size(),out.data(),out.size())==(int64_t)x.size());
   check(!memcmp(out.data(),x.data(),x.size()));return 0;};
 const double start=now_ms();printf("CPU_HOST_ONLY ");
 @LOOP@
 check(calls>=20&&now_ms()-start>=1000);
}
"""
Path("host.cpp").write_text(helper.replace("@CLOCK@",clock).replace("@LOOP@",loop))
sp.run(["objcopy","--redefine-sym","main=aceapex_cli_main","ace/src/aceapex_api.o","api.o"],check=True)
sp.run(["g++","-std=c++17","-O2","-Iace/src","host.cpp","api.o",*sorted(Path("ace/src/bwt").glob("*.o")),"ace/third_party/libsais/src/libsais.o","-lpthread","-lzstd","-o","host"],check=True)
sp.run(["sha256sum","host","host.cpp","t"],check=True)
for n,raw in (("chr1","chr1.fa"),("silesia","silesia.tar")):
    for m in ("ra-gpu","ra"):
        sp.run(["./host",n+"."+m+".aet",raw,str(int(n=="chr1" and m=="ra-gpu"))],check=True,timeout=60)
print("FREE_HOST_CONTROLS_PASS (no GPU execution)")
