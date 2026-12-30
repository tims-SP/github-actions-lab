#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <time.h>
#ifdef STATIC
#include "provider.h"
#include "caller.h"
static w2c_provider p; static w2c_caller c;
static void setup(void){wasm_rt_init();wasm2c_provider_instantiate(&p);wasm2c_caller_instantiate(&c,&p);}
static uint32_t run(uint32_t n){return w2c_caller_run(&c,n);}
#elif defined(WAMR)
#include "wasm_export.h"
static wasm_module_inst_t pi,ci;static wasm_exec_env_t pe,ce;static wasm_function_inst_t step,loop;
static void ck(int x){if(!x){fprintf(stderr,"WAMR fail\n");exit(2);}}
static uint32_t call(wasm_exec_env_t e,wasm_function_inst_t f,uint32_t x){uint32_t a[]={x};if(!wasm_runtime_call_wasm(e,f,1,a)){fprintf(stderr,"%s\n",wasm_runtime_get_exception(wasm_runtime_get_module_inst(e)));exit(2);}return a[0];}
static uint32_t bridge(wasm_exec_env_t e,uint32_t x){(void)e;return call(pe,step,x);}
static NativeSymbol sym[]={{"step",(void*)bridge,"(i)i",NULL}};
static wasm_module_t load_module(const char*path){FILE*f=fopen(path,"rb");ck(f!=NULL);fseek(f,0,SEEK_END);long n=ftell(f);rewind(f);uint8_t*b=malloc(n);ck(fread(b,1,n,f)==(size_t)n);fclose(f);char err[256]={0};wasm_module_t m=wasm_runtime_load(b,n,err,sizeof(err));if(!m){fprintf(stderr,"%s\n",err);exit(2);}return m;}
static wasm_module_inst_t load(const char*path){char err[256]={0};wasm_module_t m=load_module(path);wasm_module_inst_t i=wasm_runtime_instantiate(m,65536,0,err,sizeof(err));if(!i){fprintf(stderr,"%s\n",err);exit(2);}return i;}
static void setup(void){ck(wasm_runtime_init());
#ifdef WAMR_DIRECT
char err[256]={0};wasm_module_t m=load_module("provider.aot");if(!wasm_runtime_register_module("provider",m,err,sizeof(err))){fprintf(stderr,"%s\n",err);exit(2);}
#else
ck(wasm_runtime_register_natives("provider",sym,1));pi=load("provider.aot");pe=wasm_runtime_create_exec_env(pi,65536);step=wasm_runtime_lookup_function(pi,"step");ck(pe&&step);
#endif
ci=load("caller.aot");ce=wasm_runtime_create_exec_env(ci,65536);loop=wasm_runtime_lookup_function(ci,"run");ck(ce&&loop);}
static uint32_t run(uint32_t n){return call(ce,loop,n);}
#else
#include "wasm.h"
static wasm_engine_t* e;static wasm_store_t* s;static wasm_func_t* step,*loop;
static void ck(int x){if(!x){fprintf(stderr,"Wasmtime fail\n");exit(2);}}
static uint32_t invoke(wasm_func_t*f,uint32_t x){wasm_val_t a={.kind=WASM_I32,.of.i32=(int32_t)x},b={.kind=WASM_I32};wasm_val_vec_t av={1,&a},bv={1,&b};ck(!wasm_func_call(f,&av,&bv));return b.of.i32;}
static wasm_trap_t *bridge(const wasm_val_vec_t*a,wasm_val_vec_t*b){b->data[0].kind=WASM_I32;b->data[0].of.i32=(int32_t)invoke(step,a->data[0].of.i32);return NULL;}
static wasm_func_t* load(const char*path,wasm_extern_vec_t*imports){FILE*f=fopen(path,"rb");ck(f!=NULL);fseek(f,0,SEEK_END);long n=ftell(f);rewind(f);wasm_byte_vec_t v;wasm_byte_vec_new_uninitialized(&v,n);ck(fread(v.data,1,n,f)==(size_t)n);fclose(f);wasm_module_t*m=wasm_module_new(s,&v);ck(m!=NULL);wasm_trap_t*t=NULL;wasm_instance_t*i=wasm_instance_new(s,m,imports,&t);ck(i&&!t);wasm_extern_vec_t ex;wasm_instance_exports(i,&ex);ck(ex.size==1);return wasm_extern_as_func(ex.data[0]);}
static void setup(void){e=wasm_engine_new();s=wasm_store_new(e);wasm_extern_vec_t empty={0,NULL};step=load("provider.wasm",&empty);wasm_functype_t*ft=wasm_functype_new_1_1(wasm_valtype_new_i32(),wasm_valtype_new_i32());wasm_func_t*f=wasm_func_new(s,ft,bridge);
#ifdef DIRECT
f=step;
#endif
wasm_extern_t*x=wasm_func_as_extern(f);wasm_extern_vec_t linked={1,&x};loop=load("caller.wasm",&linked);}
static uint32_t run(uint32_t n){return invoke(loop,n);}
#endif
static double ns(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec*1e9+t.tv_nsec;}
int main(void){setup();uint32_t count=200000,expected=1;for(uint32_t i=0;i<count;i++)expected=expected*1664525u+1013904223u;double samples[7];for(int i=-1;i<7;i++){double t=ns();uint32_t got=run(count);double d=(ns()-t)/count;if(got!=expected){fprintf(stderr,"bad checksum %u != %u\n",got,expected);return 2;}if(i>=0)samples[i]=d;}
for(int i=0;i<7;i++)for(int j=i+1;j<7;j++)if(samples[j]<samples[i]){double x=samples[j];samples[j]=samples[i];samples[i]=x;}printf("CROSS_PASS n=%u checksum=%u median_ns_per_route=%.3f\n",count,expected,samples[3]);return 0;}
