#define _POSIX_C_SOURCE 200809L
#include "calc.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
extern uint32_t mix(uint32_t),memory_work(uint32_t),float_work(uint32_t);
static uint64_t now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return (uint64_t)t.tv_sec*1000000000+t.tv_nsec;}
static int cmp(const void*a,const void*b){double x=*(const double*)a,y=*(const double*)b;return (x>y)-(x<y);}
int main(void){
 wasm_rt_init();w2c_calc m;wasm2c_calc_instantiate(&m);
 const char*names[]={"mix","memory_work","float_work"};
 uint32_t (*native[])(uint32_t)={mix,memory_work,float_work};
 uint32_t (*guest[])(w2c_calc*,uint32_t)={w2c_calc_mix,w2c_calc_memory_work,w2c_calc_float_work};
 for(int k=0;k<3;k++){
  uint32_t checksum=native[k](2000000);double a[7],b[7];
  for(int j=0;j<7;j++){uint64_t t=now();uint32_t n=native[k](2000000);a[j]=(now()-t)/1e6;t=now();uint32_t g=guest[k](&m,2000000);b[j]=(now()-t)/1e6;if(n!=checksum||g!=checksum){fprintf(stderr,"FAIL checksum %s %u %u %u\n",names[k],checksum,n,g);return 1;}}
  qsort(a,7,sizeof(double),cmp);qsort(b,7,sizeof(double),cmp);
  printf("PASS_WASM2C %s checksum=%u native_ms=%.3f converted_ms=%.3f ratio=%.3f\n",names[k],checksum,a[3],b[3],b[3]/a[3]);
 }
 wasm2c_calc_free(&m);wasm_rt_free();puts("PASS_WASM2C_ALL");fflush(stdout);return 0;
}
