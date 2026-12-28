#include "aceapex_decode.h"
#include <fstream>
#include <vector>
#include <cstring>
#include <iostream>
using B=std::vector<char>;
B load(const char*p){std::ifstream f(p,std::ios::binary|std::ios::ate);B b(f.tellg());f.seekg(0);f.read(b.data(),b.size());return b;}
int main(int argc,char**argv){
 if(argc!=4)return 10;
 auto raw=load(argv[1]);auto arc=load(argv[2]);size_t g=std::stoul(argv[3]),nb=(raw.size()+g-1)/g,n=24+8*nb;
 if(arc.size()<n)return 11;
 size_t t=arc.size()-n;
 if(memcmp(arc.data()+t,"AXBSUM01",8)!=0)return 12;
 arc[t+16]^=1; // corrupt digest for block 0, not payload
 auto*h=aceapex_dec_open(arc.data(),arc.size());if(!h)return 13;
 B out(4096);
 auto r0=aceapex_dec_region(h,out.data(),out.size(),0,out.size());
 auto r1=aceapex_dec_region(h,out.data(),out.size(),g,out.size());
 bool exact=r1==4096&&!memcmp(out.data(),raw.data()+g,out.size());
 aceapex_dec_close(h);
 std::cout<<"g="<<g<<" trailer="<<n<<" first="<<r0<<" second="<<r1<<" second_exact="<<exact<<"\n";
 return (r0<0&&exact)?0:14;
}
