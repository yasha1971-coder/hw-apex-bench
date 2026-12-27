// Standalone ACEAPEX-only reproduction of region.cpp timing boundaries.
#include "aceapex_decode.h"
#include <algorithm>
#include <chrono>
#include <cstring>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <vector>
using B=std::vector<char>; using Clock=std::chrono::steady_clock;
void req(bool ok,const char* msg){if(!ok)throw std::runtime_error(msg);}
B load(const char* p){std::ifstream f(p,std::ios::binary|std::ios::ate);req(bool(f),p);B b(f.tellg());f.seekg(0);req(bool(f.read(b.data(),b.size())),p);return b;}
uint64_t le(const char* p){uint64_t n=0;for(int i=0;i<4;i++)n|=uint64_t((unsigned char)p[i])<<(8*i);return n;}
int main(int argc,char** argv){try{req(argc==7,"raw archive g header trace check|time");auto raw=load(argv[1]);auto arc=load(argv[2]);size_t g=std::stoul(argv[3]),ver=std::stoul(argv[4]);req(arc.size()>=68&&le(arc.data()+8)==ver&&le(arc.data()+20)==g&&le(arc.data()+24)==(raw.size()+g-1)/g,"incompatible geometry");std::ifstream tr(argv[5]);std::vector<size_t> offsets;size_t x;while(tr>>x){req(x<=raw.size()-4096,"offset");offsets.push_back(x);}req(offsets.size()==256,"trace");B out(std::max<size_t>(4096,g));auto* h=aceapex_dec_open(arc.data(),arc.size());req(h!=nullptr,"open");auto query=[&](size_t o,size_t n,bool check){req(aceapex_dec_region(h,out.data(),n,o,n)==int64_t(n),"region return");if(check)req(!std::memcmp(out.data(),raw.data()+o,n),"region bytes differ");};if(std::string(argv[6])=="check"){B full(raw.size());req(aceapex_decompress(arc.data(),arc.size(),full.data(),full.size())==int64_t(raw.size())&&full==raw,"whole decode differs");full[0]^=1;req(full!=raw,"negative control failed");for(size_t o=0;o<raw.size();o+=g)query(o,std::min(g,raw.size()-o),true);for(auto o:offsets)query(o,4096,true);std::cout<<"PASS full and regions\n";}else{auto end=Clock::now()+std::chrono::milliseconds(250);do{for(auto o:offsets)query(o,4096,true);}while(Clock::now()<end);for(int batch=0;batch<5;batch++){std::vector<int64_t> t;for(auto o:offsets){auto start=Clock::now();query(o,4096,false);t.push_back(std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now()-start).count());req(!std::memcmp(out.data(),raw.data()+o,4096),"timed bytes differ");}for(auto n:t)std::cout<<n<<' ';std::cout<<'\n';}}aceapex_dec_close(h);return 0;}catch(const std::exception& e){std::cerr<<e.what()<<'\n';return 1;}}
