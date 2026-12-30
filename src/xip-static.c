#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include "wasm_export.h"
extern const unsigned char cavetto_aot_start[],cavetto_aot_end[];
static uint64_t now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return (uint64_t)t.tv_sec*1000000000+t.tv_nsec;}
int main(void){
 char error[256]={0}; const size_t size=(size_t)(cavetto_aot_end-cavetto_aot_start);
 printf("STATIC_XIP bundled_bytes=%zu\n",size);fflush(stdout);
 if(!wasm_runtime_init()){puts("FAIL_RUNTIME_INIT");return 1;}
 wasm_module_t m=wasm_runtime_load((uint8_t*)cavetto_aot_start,(uint32_t)size,error,sizeof(error));
 if(!m){printf("FAIL_STATIC_LOAD %s\n",error);return 2;}
 wasm_module_inst_t i=wasm_runtime_instantiate(m,512*1024,0,error,sizeof(error));
 if(!i){printf("FAIL_STATIC_INSTANCE %s\n",error);return 3;}
 wasm_exec_env_t e=wasm_runtime_create_exec_env(i,512*1024);
 const char *names[]={"mix","memory_work","float_work"};const uint32_t expected[]={4242240881u,64871449u,515402401u};
 for(int j=0;j<3;j++){
 wasm_function_inst_t f=wasm_runtime_lookup_function(i,names[j]);if(!f)return 4;
 for(int k=0;k<3;k++){uint32_t args[1]={2000000};uint64_t t=now();if(!wasm_runtime_call_wasm(e,f,1,args)){printf("FAIL_STATIC_CALL %s\n",wasm_runtime_get_exception(i));return 5;}
 if(args[0]!=expected[j]){printf("FAIL_CHECKSUM %s %u\n",names[j],args[0]);return 6;}
 printf("PASS_STATIC_XIP %s checksum=%u ms=%.3f\n",names[j],args[0],(now()-t)/1e6);fflush(stdout);}
 }
 wasm_runtime_destroy_exec_env(e);wasm_runtime_deinstantiate(i);wasm_runtime_unload(m);wasm_runtime_destroy(); puts("PASS_STATIC_XIP_ALL");return 0;
}
