#define _POSIX_C_SOURCE 200809L
#define _DARWIN_C_SOURCE 1
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
#ifdef _WIN32
#include <windows.h>
#include <psapi.h>
#else
#include <sys/resource.h>
#endif
#ifdef STATIC_WASM2C
#include "app.h"
#elif defined(NATIVE_WAMR)
#include "wasm_export.h"
#else
#ifdef USE_WAMR
#include "wasm_c_api.h"
#else
#include "wasm.h"
#endif
#endif
static void ck(int x,const char*s){if(!x){fprintf(stderr,"FAIL %s\n",s);fflush(stderr);exit(2);}}
static double ms(void){
#ifdef _WIN32
 LARGE_INTEGER n,f;QueryPerformanceCounter(&n);QueryPerformanceFrequency(&f);return 1000.0*(double)n.QuadPart/f.QuadPart;
#else
 struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec*1000.0+t.tv_nsec/1e6;
#endif
}
static uint64_t rss(void){
#ifdef _WIN32
 PROCESS_MEMORY_COUNTERS p;ck(GetProcessMemoryInfo(GetCurrentProcess(),&p,sizeof(p)),"RSS");return p.PeakWorkingSetSize/1024;
#else
 struct rusage r;getrusage(RUSAGE_SELF,&r);
#ifdef __APPLE__
 return r.ru_maxrss/1024;
#else
 return r.ru_maxrss;
#endif
#endif
}
typedef struct Instance Instance;
#ifdef STATIC_WASM2C
struct w2c_wasi__snapshot__preview1 {Instance *owner;};
struct Instance { w2c_app guest; struct w2c_wasi__snapshot__preview1 wasi; uint64_t seed; };
static size_t msize(Instance*i){return w2c_app_memory(&i->guest)->size;}
static uint8_t *mdata(Instance*i){return w2c_app_memory(&i->guest)->data;}
#elif defined(NATIVE_WAMR)
struct Instance {wasm_module_inst_t inst;wasm_exec_env_t exec;wasm_function_inst_t init,prep,turn,out;uint64_t seed;};
static wasm_module_t wamr_module;
static size_t msize(Instance*i){uint64_t start=0,end=0;if(wasm_runtime_get_app_addr_range(i->inst,0,&start,&end)) return (size_t)(end-start);wasm_memory_inst_t m=wasm_runtime_get_default_memory(i->inst);return wasm_memory_get_cur_page_count(m)*wasm_memory_get_bytes_per_page(m);}
static uint8_t *mdata(Instance*i){return (uint8_t*)wasm_runtime_addr_app_to_native(i->inst,0);}
#else
typedef struct {Instance*i;int kind;} Binding;
struct Instance {wasm_instance_t *inst;wasm_memory_t *mem;wasm_func_t *init,*prep,*turn,*out,*initialize;Binding bindings[6];uint64_t seed;};
static wasm_engine_t *engine;static wasm_store_t *store;static wasm_module_t *module;
static size_t msize(Instance*i){return wasm_memory_data_size(i->mem);}
static uint8_t *mdata(Instance*i){return (uint8_t*)wasm_memory_data(i->mem);}
#endif
static uint8_t *mem(Instance*i,uint32_t p,size_t l){
#ifdef NATIVE_WAMR
 if(!wasm_runtime_validate_app_addr(i->inst,p,l)){fprintf(stderr,"WAMR_BOUNDS p=%u len=%zu size=%zu\n",p,l,msize(i));exit(2);}
 uint8_t*b=wasm_runtime_addr_app_to_native(i->inst,p);ck(b!=NULL||l==0,"native memory address");return b;
#else
 size_t n=msize(i);if(!(p<=n&&l<=n-p)){fprintf(stderr,"MEM_BOUNDS p=%u len=%zu size=%zu\n",p,l,n);exit(2);}return mdata(i)+p;
#endif
}
static void w32(Instance*i,uint32_t p,uint32_t v){uint8_t*b=mem(i,p,4);for(int j=0;j<4;j++)b[j]=(uint8_t)(v>>(8*j));}
static uint32_t r32(Instance*i,uint32_t p){uint8_t*b=mem(i,p,4);return (uint32_t)b[0]|(uint32_t)b[1]<<8|(uint32_t)b[2]<<16|(uint32_t)b[3]<<24;}
/* Six known imports; deterministic random fixture only for reproducible HashMap order.
   Not a general WASI implementation or a production RNG. */
static uint32_t rng(Instance*i,uint32_t ptr,uint32_t len){uint8_t*p=mem(i,ptr,len);for(uint32_t j=0;j<len;j++){uint64_t x=i->seed;x^=x<<13;x^=x>>7;x^=x<<17;i->seed=x;p[j]=(uint8_t)x;}return 0;}
static uint32_t envsize(Instance*i,uint32_t a,uint32_t b){w32(i,a,0);w32(i,b,0);return 0;}
static uint32_t clk(Instance*i,uint32_t id,uint64_t precision,uint32_t p){(void)precision;uint64_t ns=id==0?(uint64_t)time(NULL)*1000000000ull:(uint64_t)(ms()*1000000.0);uint8_t*b=mem(i,p,8);for(int j=0;j<8;j++)b[j]=(uint8_t)(ns>>(8*j));return 0;}
static uint32_t fdwrite(Instance*i,uint32_t fd,uint32_t p,uint32_t cnt,uint32_t out){if(fd!=1&&fd!=2)return 8;uint32_t n=0;for(uint32_t j=0;j<cnt;j++){uint32_t ptr=r32(i,p+8*j),len=r32(i,p+8*j+4);fwrite(mem(i,ptr,len),1,len,stderr);n+=len;}w32(i,out,n);return 0;}
#ifdef STATIC_WASM2C
typedef struct w2c_wasi__snapshot__preview1 WI;
u32 w2c_wasi__snapshot__preview1_random_get(WI*w,u32 a,u32 b){return rng(w->owner,a,b);}
u32 w2c_wasi__snapshot__preview1_environ_get(WI*w,u32 a,u32 b){(void)w;(void)a;(void)b;return 0;}
u32 w2c_wasi__snapshot__preview1_environ_sizes_get(WI*w,u32 a,u32 b){return envsize(w->owner,a,b);}
u32 w2c_wasi__snapshot__preview1_clock_time_get(WI*w,u32 a,u64 b,u32 c){return clk(w->owner,a,b,c);}
u32 w2c_wasi__snapshot__preview1_fd_write(WI*w,u32 a,u32 b,u32 c,u32 d){return fdwrite(w->owner,a,b,c,d);}
void w2c_wasi__snapshot__preview1_proc_exit(WI*w,u32 a){(void)w;fprintf(stderr,"unexpected proc_exit %u\n",a);exit(2);}
static void startup(const char*path){(void)path;wasm_rt_init();}
static void instance(Instance*i){i->seed=123456789;i->wasi.owner=i;wasm2c_app_instantiate(&i->guest,&i->wasi);w2c_app_0x5Finitialize(&i->guest);}
static uint32_t init(Instance*i,unsigned a){return w2c_app_init(&i->guest,a);}
static uint32_t prep(Instance*i,uint32_t n){return w2c_app_prepare_input(&i->guest,n);}
static uint32_t turn(Instance*i){return w2c_app_turn(&i->guest);}
static uint32_t out(Instance*i){return w2c_app_output_ptr(&i->guest);}
#elif defined(NATIVE_WAMR)
static Instance* owner(wasm_exec_env_t e){Instance*i=wasm_runtime_get_custom_data(wasm_runtime_get_module_inst(e));ck(i!=NULL,"native WASI owner");return i;}
static uint32_t nrng(wasm_exec_env_t e,uint32_t a,uint32_t b){return rng(owner(e),a,b);}
static uint32_t nenv(wasm_exec_env_t e,uint32_t a,uint32_t b){(void)e;(void)a;(void)b;return 0;}
static uint32_t nsize(wasm_exec_env_t e,uint32_t a,uint32_t b){return envsize(owner(e),a,b);}
static uint32_t nclk(wasm_exec_env_t e,uint32_t a,uint64_t b,uint32_t c){return clk(owner(e),a,b,c);}
static uint32_t nwrite(wasm_exec_env_t e,uint32_t a,uint32_t b,uint32_t c,uint32_t d){return fdwrite(owner(e),a,b,c,d);}
static void nexit(wasm_exec_env_t e,uint32_t a){(void)e;fprintf(stderr,"unexpected proc_exit %u\n",a);exit(2);}
static NativeSymbol symbols[]={
 {"random_get",(void*)nrng,"(ii)i",NULL},{"environ_get",(void*)nenv,"(ii)i",NULL},{"environ_sizes_get",(void*)nsize,"(ii)i",NULL},
 {"clock_time_get",(void*)nclk,"(iIi)i",NULL},{"fd_write",(void*)nwrite,"(iiii)i",NULL},{"proc_exit",(void*)nexit,"(i)",NULL}};
static void startup(const char*path){
 ck(wasm_runtime_init(),"runtime init");ck(wasm_runtime_register_natives("wasi_snapshot_preview1",symbols,6),"native imports");
 FILE*f=fopen(path,"rb");ck(f!=NULL,"guest file");fseek(f,0,SEEK_END);long n=ftell(f);rewind(f);ck(n>0,"guest size");uint8_t*b=malloc(n);ck(fread(b,1,n,f)==(size_t)n,"guest read");fclose(f);
 char error[256]={0};wamr_module=wasm_runtime_load(b,n,error,sizeof(error));if(!wamr_module)fprintf(stderr,"LOAD %s\n",error);ck(wamr_module!=NULL,"module");
}
static uint32_t ncall(Instance*i,wasm_function_inst_t f,int argc,uint32_t n){ck(f!=NULL,"native export");uint32_t argv[2]={n,0};if(!wasm_runtime_call_wasm(i->exec,f,argc,argv)){fprintf(stderr,"TRAP %s\n",wasm_runtime_get_exception(i->inst));exit(2);}return argv[0];}
static void instance(Instance*i){char error[256]={0};i->seed=123456789;i->inst=wasm_runtime_instantiate(wamr_module,1024*1024,0,error,sizeof(error));if(!i->inst)fprintf(stderr,"INSTANTIATE %s\n",error);ck(i->inst!=NULL,"instance");
 wasm_runtime_set_custom_data(i->inst,i);i->exec=wasm_runtime_create_exec_env(i->inst,1024*1024);ck(i->exec!=NULL,"exec env");
 i->init=wasm_runtime_lookup_function(i->inst,"init");i->prep=wasm_runtime_lookup_function(i->inst,"prepare_input");i->turn=wasm_runtime_lookup_function(i->inst,"turn");i->out=wasm_runtime_lookup_function(i->inst,"output_ptr");
 ncall(i,wasm_runtime_lookup_function(i->inst,"_initialize"),0,0);
}
static uint32_t init(Instance*i,unsigned a){return ncall(i,i->init,1,a);}
static uint32_t prep(Instance*i,uint32_t n){return ncall(i,i->prep,1,n);}
static uint32_t turn(Instance*i){return ncall(i,i->turn,0,0);}
static uint32_t out(Instance*i){return ncall(i,i->out,0,0);}
#else
static int eq(const wasm_name_t*n,const char*s){size_t l=n->size;if(l&&n->data[l-1]==0)l--;return l==strlen(s)&&!memcmp(n->data,s,l);}
static wasm_trap_t *dispatch(void*env,const wasm_val_vec_t*a,wasm_val_vec_t*r){Binding*b=env;Instance*i=b->i;uint32_t v=0;
#define A(k) ((uint32_t)a->data[k].of.i32)
 switch(b->kind){case 0:v=rng(i,A(0),A(1));break;case 1:break;case 2:v=envsize(i,A(0),A(1));break;case 3:v=clk(i,A(0),(uint64_t)a->data[1].of.i64,A(2));break;case 4:v=fdwrite(i,A(0),A(1),A(2),A(3));break;case 5:fprintf(stderr,"unexpected proc_exit %u\n",A(0));exit(2);}
 r->data[0].kind=WASM_I32;r->data[0].of.i32=v;return NULL;
}
static uint32_t call(wasm_func_t*f,int argc,uint32_t n,int ret){wasm_val_t av[1]={{.kind=WASM_I32,.of.i32=(int32_t)n}},rv[1]={{.kind=WASM_I32}};wasm_val_vec_t a={argc,av},r={ret,rv};
#ifdef USE_WAMR
 a.num_elems=argc;a.size_of_elem=sizeof(wasm_val_t);r.num_elems=ret;r.size_of_elem=sizeof(wasm_val_t);
#endif
 wasm_trap_t*t=wasm_func_call(f,&a,&r);if(t){wasm_message_t m;wasm_trap_message(t,&m);fprintf(stderr,"TRAP %.*s\n",(int)m.size,m.data);exit(2);}return ret?(uint32_t)rv[0].of.i32:0;}
static void startup(const char*path){engine=wasm_engine_new();ck(engine!=NULL,"engine");store=wasm_store_new(engine);ck(store!=NULL,"store");
 FILE*f=fopen(path,"rb");ck(f!=NULL,"guest file");fseek(f,0,SEEK_END);long n=ftell(f);rewind(f);ck(n>0,"guest size");wasm_byte_vec_t bin;wasm_byte_vec_new_uninitialized(&bin,n);ck(fread(bin.data,1,n,f)==(size_t)n,"guest read");fclose(f);
#ifdef USE_WAMR
 bin.num_elems=bin.size;
#endif
 module=wasm_module_new(store,&bin);ck(module!=NULL,"module");}
static wasm_extern_t* lookup(wasm_exporttype_vec_t*et,wasm_extern_vec_t*ev,const char*name){for(size_t j=0;j<ev->size;j++)if(eq(wasm_exporttype_name(et->data[j]),name))return ev->data[j];ck(0,name);return NULL;}
static void instance(Instance*i){i->seed=123456789;wasm_importtype_vec_t it;wasm_module_imports(module,&it);ck(it.size==6,"WASI import count");wasm_extern_vec_t vec;wasm_extern_vec_new_uninitialized(&vec,it.size);
 const char*names[]={"random_get","environ_get","environ_sizes_get","clock_time_get","fd_write","proc_exit"};
 for(size_t j=0;j<it.size;j++){ck(eq(wasm_importtype_module(it.data[j]),"wasi_snapshot_preview1"),"WASI namespace");int k;for(k=0;k<6;k++)if(eq(wasm_importtype_name(it.data[j]),names[k]))break;ck(k<6,"WASI name");i->bindings[j]=(Binding){i,k};const wasm_functype_t*ft=wasm_externtype_as_functype_const(wasm_importtype_type(it.data[j]));ck(ft!=NULL,"WASI type");wasm_func_t*f=wasm_func_new_with_env(store,ft,dispatch,&i->bindings[j],NULL);ck(f!=NULL,"import");vec.data[j]=wasm_func_as_extern(f);}
 wasm_trap_t*trap=NULL;
#ifdef USE_WAMR
 vec.num_elems=vec.size;i->inst=wasm_instance_new_with_args(store,module,&vec,&trap,1024*1024,0);
#else
 i->inst=wasm_instance_new(store,module,&vec,&trap);
#endif
 if(trap){wasm_message_t m;wasm_trap_message(trap,&m);fprintf(stderr,"INSTANTIATION %.*s\n",(int)m.size,m.data);}ck(i->inst!=NULL&&!trap,"instance");
 wasm_exporttype_vec_t et;wasm_module_exports(module,&et);wasm_extern_vec_t ev;wasm_instance_exports(i->inst,&ev);
#define FN(n) wasm_extern_as_func(lookup(&et,&ev,n))
 i->mem=wasm_extern_as_memory(lookup(&et,&ev,"memory"));i->init=FN("init");i->prep=FN("prepare_input");i->turn=FN("turn");i->out=FN("output_ptr");i->initialize=FN("_initialize");call(i->initialize,0,0,0);
}
static uint32_t init(Instance*i,unsigned a){return call(i->init,1,a,1);}
static uint32_t prep(Instance*i,uint32_t n){return call(i->prep,1,n,1);}
static uint32_t turn(Instance*i){return call(i->turn,0,0,1);}
static uint32_t out(Instance*i){return call(i->out,0,0,1);}
#endif
typedef struct {uint32_t app,len;uint8_t*data;} Row;
static uint32_t read32(FILE*f){uint8_t b[4];ck(fread(b,1,4,f)==4,"trace read");return b[0]|(uint32_t)b[1]<<8|(uint32_t)b[2]<<16|(uint32_t)b[3]<<24;}
static void result(Instance*i,int a,int seq,uint32_t n){uint32_t p=out(i);uint8_t*b=mem(i,p,n);printf("APP_RESULT %d %d %.*s\n",a,seq,(int)n,b);}
int main(int argc,char**argv){const char*gf=argc>1?argv[1]:"guest.wasm";char bundle[4096];const char*tf=argc>2?argv[2]:"trace.bin";
#ifdef __APPLE__
 if(argc<3){const char*s=strrchr(argv[0],'/');if(s&&s-argv[0]<4000){snprintf(bundle,sizeof(bundle),"%.*s/trace.bin",(int)(s-argv[0]),argv[0]);tf=bundle;}}
#endif
 FILE*f=fopen(tf,"rb");ck(f!=NULL,"trace file");uint32_t count=read32(f);ck(count==128,"trace count");Row*rows=calloc(count,sizeof(Row));for(uint32_t j=0;j<count;j++){Row*r=&rows[j];r->app=read32(f);r->len=read32(f);ck(r->app<3&&r->len<1000000,"trace record");r->data=malloc(r->len);ck(fread(r->data,1,r->len,f)==r->len,"trace payload");}fclose(f);
 double t=ms();startup(gf);double load=ms()-t;Instance apps[3]={0};t=ms();for(int a=0;a<3;a++)instance(&apps[a]);double inst=ms()-t;
 printf("APP_START load_ms=%.6f instance3_ms=%.6f\n",load,inst);fflush(stdout);
 for(int round=0;round<8;round++){double core[3]={0},boundary[3]={0},boot[3]={0},t0;uint64_t ob[3]={0},ib[3]={0};
 for(int a=0;a<3;a++){t0=ms();uint32_t n=init(&apps[a],a);boot[a]=ms()-t0;ck(n>0,"init output");if(!round)result(&apps[a],a,-1,n);}
 for(uint32_t j=0;j<count;j++){Row*r=&rows[j];Instance*i=&apps[r->app];t0=ms();uint32_t p=prep(i,r->len);memcpy(mem(i,p,r->len),r->data,r->len);double t1=ms();uint32_t n=turn(i);double t2=ms();uint32_t q=out(i);uint8_t*ptr=mem(i,q,n);ck(n>0&&ptr[0]=='{',"turn JSON");double t3=ms();core[r->app]+=t2-t1;boundary[r->app]+=(t1-t0)+(t3-t2);ib[r->app]+=r->len;ob[r->app]+=n;if(!round)printf("APP_RESULT %d %u %.*s\n",r->app,j,(int)n,ptr);}
 for(int a=0;a<3;a++)printf("APP_ROUND %d %d core_ms=%.6f boundary_ms=%.6f boot_ms=%.6f input_bytes=%llu output_bytes=%llu linear_bytes=%zu peak_rss_kib=%llu\n",round,a,core[a],boundary[a],boot[a],(unsigned long long)ib[a],(unsigned long long)ob[a],msize(&apps[a]),(unsigned long long)rss());fflush(stdout);
 }
 puts("PASS_APP_REPLAY");return 0;}
