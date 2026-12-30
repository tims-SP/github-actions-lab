#define _POSIX_C_SOURCE 200809L
#ifdef USE_WAMR
#include <wasm_c_api.h>
#else
#include <wasm.h>
#endif
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
extern uint32_t mix(uint32_t), memory_work(uint32_t), float_work(uint32_t);
static uint64_t now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return (uint64_t)t.tv_sec*1000000000+t.tv_nsec;}
static void check(int ok,const char *msg){if(!ok){fprintf(stderr,"FAIL %s\n",msg);exit(1);}}
static int cmp(const void *a,const void *b){double x=*(const double*)a,y=*(const double*)b;return (x>y)-(x<y);}
static wasm_func_t *find_func(wasm_exporttype_vec_t *et,wasm_extern_vec_t *ev,const char *name) {
 for(size_t i=0;i<et->size;i++){const wasm_name_t *n=wasm_exporttype_name(et->data[i]);size_t z=n->size;if(z&&n->data[z-1]==0)z--;
 if(z==strlen(name)&&memcmp(name,n->data,z)==0)return wasm_extern_as_func(ev->data[i]);}
 return NULL;
}
static uint32_t call(wasm_func_t *f,uint32_t n) {
 wasm_val_t av[1]={{.kind=WASM_I32,.of.i32=n}},rv[1]={{.kind=WASM_I32}};
 wasm_val_vec_t a={1,av},r={1,rv};
#ifdef USE_WAMR
 a.num_elems=1;a.size_of_elem=sizeof(wasm_val_t);r.num_elems=1;r.size_of_elem=sizeof(wasm_val_t);
#endif
 check(!wasm_func_call(f,&a,&r),"wasm call");return (uint32_t)rv[0].of.i32;
}
int main(int argc,char **argv) {
 check(argc==2,"usage"); FILE *f=fopen(argv[1],"rb");check(f!=NULL,"open");fseek(f,0,SEEK_END);long len=ftell(f);rewind(f);
 uint64_t st=now();wasm_engine_t *e=wasm_engine_new();check(e!=NULL,"engine");
 wasm_store_t *s=wasm_store_new(e);wasm_byte_vec_t bin;wasm_byte_vec_new_uninitialized(&bin,len);check(fread(bin.data,1,len,f)==(size_t)len,"read");fclose(f);
#ifdef USE_WAMR
 bin.num_elems=bin.size;
#endif
 wasm_module_t *m=wasm_module_new(s,&bin);check(m!=NULL,"load");double load=(now()-st)/1e6;wasm_extern_vec_t imports;wasm_extern_vec_new_uninitialized(&imports,0);
 wasm_trap_t *trap=NULL;st=now();
#ifdef USE_WAMR
 imports.num_elems=0;
 wasm_instance_t *inst=wasm_instance_new_with_args(s,m,&imports,&trap,512*1024,0);
#else
 wasm_instance_t *inst=wasm_instance_new(s,m,&imports,&trap);
#endif
 check(inst!=NULL&&!trap,"instance");double instance=(now()-st)/1e6;
 printf("PASS_INIT bytes=%ld load_ms=%.3f instance_ms=%.3f\n",len,load,instance);
 wasm_exporttype_vec_t et;wasm_module_exports(m,&et);wasm_extern_vec_t ev;wasm_instance_exports(inst,&ev);
 const char *names[]={"mix","memory_work","float_work"};uint32_t (*native[])(uint32_t)={mix,memory_work,float_work};
 const uint32_t count=2000000;
 for(int k=0;k<3;k++){
 wasm_func_t *fn=find_func(&et,&ev,names[k]);check(fn!=NULL,"export");
 uint32_t expected=native[k](count);check(call(fn,count)==expected,"warmup checksum");
 double wasm[7],host[7];
 for(int j=0;j<7;j++){st=now();uint32_t n=native[k](count);host[j]=(now()-st)/1e6;check(n==expected,"native checksum");st=now();uint32_t w=call(fn,count);wasm[j]=(now()-st)/1e6;check(w==expected,"wasm checksum");}
 qsort(wasm,7,sizeof(double),cmp);qsort(host,7,sizeof(double),cmp);
 printf("PASS_COMPUTE %s checksum=%u native_ms=%.3f wasm_ms=%.3f slowdown=%.3f min=%.3f max=%.3f\n",names[k],expected,host[3],wasm[3],wasm[3]/host[3],wasm[0],wasm[6]);fflush(stdout);}
 return 0;
}
