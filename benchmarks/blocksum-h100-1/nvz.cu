// Optional reference. No verification in timer. The stream and output stay resident.
// Each end-to-end pass includes launch, synchronization and one four-byte D2H copy.
#include <cuda_runtime.h>
#include <nvcomp/zstd.h>
#include <zstd.h>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <chrono>
#include <vector>
#include <algorithm>
#define ENSURE(x) do { if(!(x)) {fprintf(stderr,"nvz failure: %s (%d)\n",#x,__LINE__);return 1;} } while(0)
#define CK(x) ENSURE((x)==cudaSuccess)
double now(){return std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now().time_since_epoch()).count();}
double highmed(std::vector<double> x){std::sort(x.begin(),x.end());return x[x.size()/2];}
int main(int argc,char** argv){
 ENSURE(argc==4);
 FILE* f=fopen(argv[1],"rb"); ENSURE(f);
 ENSURE(fseek(f,0,SEEK_END)==0);long len=ftell(f);ENSURE(len>0 && len<300000000);rewind(f);
 const size_t n=size_t(len),bs=65536,count=(n+bs-1)/bs;
 std::vector<uint8_t> in(n),out(n),packed,tmp(ZSTD_compressBound(bs));
 std::vector<size_t> clen(count),plen(count),off(count),act(count);
 ENSURE(fread(in.data(),1,n,f)==n);fclose(f);
 for(size_t i=0;i<count;i++){
   plen[i]=std::min(bs,n-i*bs);off[i]=packed.size();
   clen[i]=ZSTD_compress(tmp.data(),tmp.size(),in.data()+i*bs,plen[i],3);
   ENSURE(!ZSTD_isError(clen[i]));
   ENSURE(ZSTD_decompress(out.data()+i*bs,plen[i],tmp.data(),clen[i])==plen[i]);
   packed.insert(packed.end(),tmp.begin(),tmp.begin()+clen[i]);
 }
 ENSURE(out==in); FILE* z=fopen(argv[2],"wb");ENSURE(z);
 ENSURE(fwrite(packed.data(),1,packed.size(),z)==packed.size());ENSURE(fclose(z)==0);
 printf("ZSTD %s input=%zu compressed=%zu level=3 chunk=65536 n=%zu version=%s CPU_EXACT\n",argv[1],n,packed.size(),count,ZSTD_versionString());
 if(!strcmp(argv[3],"preflight"))return 0;
 ENSURE(!strcmp(argv[3],"run"));
 uint8_t *dIn,*dOut;void *work; void **ci,**uo; size_t *dc,*du,*da;
 std::vector<void*> cp(count),op(count);std::vector<nvcompStatus_t> states(count);
 nvcompStatus_t *st;cudaStream_t stream;CK(cudaStreamCreate(&stream));
 CK(cudaMalloc(&dIn,packed.size()));CK(cudaMalloc(&dOut,n));
 CK(cudaMemcpy(dIn,packed.data(),packed.size(),cudaMemcpyHostToDevice));
 for(size_t i=0;i<count;i++){cp[i]=dIn+off[i];op[i]=dOut+bs*i;}
 auto init=[](auto& p,const auto& v){
   size_t b=v.size()*sizeof(v[0]);return cudaMalloc(&p,b)==cudaSuccess &&
     cudaMemcpy(p,v.data(),b,cudaMemcpyHostToDevice)==cudaSuccess;
 };
 ENSURE(init(ci,cp)&&init(uo,op)&&init(dc,clen)&&init(du,plen));
 CK(cudaMalloc(&da,count*sizeof(*da)));CK(cudaMalloc(&st,count*sizeof(*st)));
 size_t ws=0; auto opts=nvcompBatchedZstdDecompressDefaultOpts;
 ENSURE(nvcompBatchedZstdDecompressGetTempSizeAsync(count,bs,opts,&ws,n)==nvcompSuccess);
 CK(cudaMalloc(&work,ws?ws:8));static_assert(sizeof(nvcompStatus_t)==4);
 auto once=[&](){
   nvcompStatus_t s;
   ENSURE(nvcompBatchedZstdDecompressAsync((const void* const*)ci,dc,du,da,count,work,ws,(void* const*)uo,opts,st,stream)==nvcompSuccess);
   CK(cudaStreamSynchronize(stream));CK(cudaMemcpy(&s,st,4,cudaMemcpyDeviceToHost));ENSURE(s==nvcompSuccess);
   return 0;
 };
 auto check=[&](){
   CK(cudaMemcpy(act.data(),da,sizeof(*da)*count,cudaMemcpyDeviceToHost));
   CK(cudaMemcpy(states.data(),st,sizeof(*st)*count,cudaMemcpyDeviceToHost));
   CK(cudaMemcpy(out.data(),dOut,n,cudaMemcpyDeviceToHost));
   ENSURE(act==plen && out==in);
   for(auto s:states) ENSURE(s==nvcompSuccess);
   return 0;
 };
 CK(cudaMemset(dOut,0xa5,n));ENSURE(once()==0&&check()==0);
 double t=now();int w=0;
 while(w<20 || now()-t<1000){ENSURE(once()==0);w++;}
 printf("NV_WARM %d %.6f\n",w,now()-t);
 std::vector<double> all,half[2];
 for(int r=0;r<31;r++){
   t=now();ENSURE(once()==0);double m=now()-t;all.push_back(m);half[r&1].push_back(m);
   ENSURE(check()==0);printf("NV_MS %d %.9f\n",r,m);
 }
 double a=highmed(half[0]),b=highmed(half[1]);
 printf("NV_EXACT 31/31 median_ms=%.9f AA_pct=%.6f\n",highmed(all),100*(std::max(a,b)/std::min(a,b)-1));
 return 0;
}
