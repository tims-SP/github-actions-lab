#define _POSIX_C_SOURCE 200809L
#include <wasm.h>
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <time.h>
#include <string.h>
static uint64_t now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return (uint64_t)t.tv_sec*1000000000+t.tv_nsec;}
static void ck(int v,const char *msg){if(!v){fprintf(stderr,"FAIL_CACHE %s\n",msg);exit(1);}}
int main(int argc,char **argv){
 ck(argc==2,"args");FILE *f=fopen(argv[1],"rb");ck(f!=NULL,"file");fseek(f,0,SEEK_END);long n=ftell(f);rewind(f);wasm_byte_vec_t bin;wasm_byte_vec_new_uninitialized(&bin,n);ck(fread(bin.data,1,n,f)==(size_t)n,"read");fclose(f);
 wasm_engine_t *e=wasm_engine_new();wasm_store_t *s=wasm_store_new(e);wasm_extern_vec_t imports;wasm_extern_vec_new_empty(&imports);
 wasm_module_t *cached=wasm_module_new(s,&bin);ck(cached!=NULL,"module");
 for(int mode=0;mode<2;mode++){
 uint64_t t=now();int count=100;
 for(int j=0;j<count;j++){
 wasm_module_t *m=mode?cached:wasm_module_new(s,&bin);ck(m!=NULL,"module");
 wasm_trap_t *trap=NULL;wasm_instance_t *i=wasm_instance_new(s,m,&imports,&trap);ck(i!=NULL&&!trap,"instance");
 wasm_exporttype_vec_t et;wasm_module_exports(m,&et);wasm_extern_vec_t ex;wasm_instance_exports(i,&ex);wasm_func_t *fn=NULL;
 for(size_t q=0;q<et.size;q++){const wasm_name_t *name=wasm_exporttype_name(et.data[q]);if((name->size==3||(name->size==4&&name->data[3]==0))&&!memcmp(name->data,"mix",3))fn=wasm_extern_as_func(ex.data[q]);}
 ck(fn!=NULL,"export");wasm_val_t av[1]={{.kind=WASM_I32,.of.i32=2000000}},rv[1]={{.kind=WASM_I32}};wasm_val_vec_t a={1,av},r={1,rv};
 /* Only check the full computation once per mode; short calls validate every instance. */
 if(j)av[0].of.i32=0;
 ck(!wasm_func_call(fn,&a,&r),"call");ck((uint32_t)rv[0].of.i32==(j?123456789u:4242240881u),"checksum");
 wasm_exporttype_vec_delete(&et);wasm_extern_vec_delete(&ex);wasm_instance_delete(i);if(!mode)wasm_module_delete(m);
 }
 printf("PASS_WASMI_CACHE mode=%s count=%d total_ms=%.3f\n",mode?"reuse_module":"recompile_module",count,(now()-t)/1e6);fflush(stdout);
 }
 wasm_module_delete(cached);wasm_extern_vec_delete(&imports);wasm_store_delete(s);wasm_engine_delete(e);wasm_byte_vec_delete(&bin);return 0;
}
