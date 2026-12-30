#define _POSIX_C_SOURCE 200809L
#ifdef USE_WAMR
#include <wasm_c_api.h>
#else
#include <wasm.h>
#endif
#include <sqlite3.h>
#include <zlib.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <time.h>
#include <pthread.h>
#include <stdatomic.h>
#include <assert.h>

enum Kind { VOID,T32,T64,STR,BYTES,HANDLE,REC,RESULT };
typedef struct { int kind,aux,size,record; } Ty;
typedef struct { const char *name; int op,nargs,np,nr; Ty args[3],ret; wasm_valkind_t params[6],results[1]; } Desc;
#include "abi.h"

typedef struct { uint64_t a,b; const uint8_t *p; uint32_t len,tag; } Value;
typedef struct { uint32_t id,type; sqlite3 *db; pthread_t worker; atomic_uint status; int millis; } Entry;
typedef struct { wasm_store_t *store; wasm_memory_t *mem; wasm_func_t *realloc_fn; Entry entries[32]; uint32_t next,active; } Context;
typedef struct { Context *ctx; const Desc *d; } Binding;

static void check(int ok,const char *why){if(!ok){fprintf(stderr,"FAIL %s\n",why);abort();}}
static uint64_t nanos(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return (uint64_t)t.tv_sec*1000000000ull+t.tv_nsec;}
static void sleep_ms(int n){struct timespec t={n/1000,(n%1000)*1000000L};nanosleep(&t,NULL);}
static uint8_t *memory(Context *c,uint32_t p,size_t len){
 size_t n=wasm_memory_data_size(c->mem);check(p<=n && len<=n-p,"linear-memory bounds");
 return (uint8_t*)wasm_memory_data(c->mem)+p;
}
static void write32(uint8_t *p,uint32_t v){for(int i=0;i<4;i++)p[i]=(uint8_t)(v>>(8*i));}
static void write64(uint8_t *p,uint64_t v){for(int i=0;i<8;i++)p[i]=(uint8_t)(v>>(8*i));}
static uint32_t guest_realloc(Context *c,uint32_t len){
 wasm_val_t av[4]={{.kind=WASM_I32,.of.i32=0},{.kind=WASM_I32,.of.i32=0},{.kind=WASM_I32,.of.i32=1},{.kind=WASM_I32,.of.i32=(int32_t)len}},rv[1]={{.kind=WASM_I32}};
 wasm_val_vec_t a={4,av},r={1,rv};
#ifdef USE_WAMR
 a.num_elems=4;a.size_of_elem=sizeof(wasm_val_t);r.num_elems=1;r.size_of_elem=sizeof(wasm_val_t);
#endif
 wasm_trap_t *t=wasm_func_call(c->realloc_fn,&a,&r);check(!t,"guest cabi_realloc");
 return (uint32_t)rv[0].of.i32;
}
static Entry *entry(Context *c,uint32_t id,int kind){
 for(int i=0;i<32;i++)if(c->entries[i].id==id && id && c->entries[i].type==kind)return &c->entries[i];
 check(0,"invalid resource handle/type");return NULL;
}
static Entry *allocate(Context *c,int type){
 for(int i=0;i<32;i++)if(!c->entries[i].id){Entry *e=&c->entries[i];e->id=++c->next;e->type=type;c->active++;return e;}
 check(0,"table full");return NULL;
}
static int rows(void *n,int count,char **vals,char **names){(void)count;(void)vals;(void)names;(*(uint32_t*)n)++;return 0;}
static void *worker(void *v){Entry *e=v;sqlite3_sleep(e->millis);unsigned zero=0;atomic_compare_exchange_strong(&e->status,&zero,1);return NULL;}
static char *c_string(Value v){check(!memchr(v.p,0,v.len),"embedded NUL");char *s=malloc((size_t)v.len+1);check(s!=NULL,"allocation");memcpy(s,v.p,v.len);s[v.len]=0;return s;}
/* Business calls, not ABI wrappers. Actual native SQLite and zlib. */
static Value provider(Context *c,const Desc *d,Value *v){
 Value r={0};Entry *e;char *s;int rc;sqlite3_int64 a,b;
 switch(d->op){
 case OP_SQLITE3_LIBVERSION_NUMBER:r.a=sqlite3_libversion_number();break;
 case OP_SQLITE3_THREADSAFE:r.a=sqlite3_threadsafe();break;
 case OP_SQLITE3_LIBVERSION:r.p=(const uint8_t*)sqlite3_libversion();break;
 case OP_SQLITE3_ERRSTR:r.p=(const uint8_t*)sqlite3_errstr((int)v[0].a);break;
 case OP_ZLIB_VERSION:r.p=(const uint8_t*)zlibVersion();break;
 case OP_DB_OPEN:s=c_string(v[0]);e=allocate(c,1);rc=sqlite3_open(s,&e->db);free(s);check(!rc,"sqlite open");r.a=e->id;break;
 case OP_DB_EXEC_COUNT:s=c_string(v[1]);e=entry(c,v[0].a,1);{uint32_t n=0;rc=sqlite3_exec(e->db,s,rows,&n,NULL);r.tag=rc!=0;r.a=rc?rc:n;}free(s);break;
 case OP_SQLITE_STATUS:rc=sqlite3_status64(v[0].a,&a,&b,v[1].a);r.tag=rc!=0;r.a=rc?(uint64_t)rc:(uint64_t)a;r.b=rc?0:(uint64_t)b;break;
 case OP_SQLITE3_SLEEP:r.a=sqlite3_sleep((int)v[0].a);break;
 case OP_SQLITE3_SLEEP_ASYNC:e=allocate(c,2);e->millis=(int)v[0].a;atomic_init(&e->status,0);check(!pthread_create(&e->worker,NULL,worker,e),"spawn");r.a=e->id;break;
 case OP_COMPRESS_BOUND:r.a=compressBound((uLong)v[0].a);break;
 case OP_CRC32:r.a=crc32((uLong)v[0].a,v[1].p,v[1].len);break;
 case OP_TASK_POLL:r.a=atomic_load(&entry(c,v[0].a,2)->status);break;
 case OP_TASK_CANCEL:{unsigned zero=0;atomic_compare_exchange_strong(&entry(c,v[0].a,2)->status,&zero,2);}break;
 case OP_RESOURCE_DROP_DB:e=entry(c,v[0].a,1);check(sqlite3_close_v2(e->db)==0,"sqlite close");e->id=0;c->active--;break;
 case OP_RESOURCE_DROP_TASK:e=entry(c,v[0].a,2);pthread_join(e->worker,NULL);e->id=0;c->active--;break;
 default:check(0,"unhandled operation");
 }
 if(d->ret.kind==STR)r.len=(uint32_t)strlen((const char*)r.p);
 return r;
}
static wasm_trap_t *dispatch(void *env,const wasm_val_vec_t *a,wasm_val_vec_t *out){
 Binding *b=env;Context *c=b->ctx;const Desc *d=b->d;Value vals[3]={{0}};int k=0;
 check(a->size==d->np && out->size==d->nr,"flat arity");
 for(int i=0;i<d->nargs;i++){
  Ty t=d->args[i];Value *v=&vals[i];
  if(t.kind==T64)v->a=(uint64_t)a->data[k++].of.i64;
  else if(t.kind==STR||t.kind==BYTES){uint32_t p=a->data[k++].of.i32;v->len=a->data[k++].of.i32;v->p=memory(c,p,v->len);}
  else{v->a=(uint32_t)a->data[k++].of.i32;if(t.kind==HANDLE)(void)entry(c,v->a,t.aux);}
 }
 Value r=provider(c,d,vals);Ty t=d->ret;
 switch(t.kind){
 case VOID:break;
 case T32:case HANDLE:out->data[0].kind=WASM_I32;out->data[0].of.i32=(int32_t)r.a;break;
 case T64:out->data[0].kind=WASM_I64;out->data[0].of.i64=(int64_t)r.a;break;
 case STR:{uint32_t pos=guest_realloc(c,r.len);memcpy(memory(c,pos,r.len),r.p,r.len);uint8_t *ret=memory(c,a->data[k].of.i32,t.size);write32(ret,pos);write32(ret+4,r.len);}break;
 case RESULT:{uint8_t *ret=memory(c,a->data[k].of.i32,t.size);memset(ret,0,t.size);ret[0]=(uint8_t)r.tag;if(t.record&&!r.tag){write64(ret+t.aux,r.a);write64(ret+t.aux+8,r.b);}else write32(ret+t.aux,(uint32_t)r.a);}break;
 default:check(0,"unsupported result lowering");
 }
 return NULL;
}
static int eq(const wasm_name_t *n,const char *s){size_t len=n->size;if(len&&n->data[len-1]==0)len--;return len==strlen(s)&&memcmp(n->data,s,len)==0;}
static const Desc *lookup(const wasm_name_t *n){for(size_t i=0;i<sizeof(descs)/sizeof(*descs);i++)if(eq(n,descs[i].name))return &descs[i];return NULL;}
static wasm_extern_t *export_named(const wasm_exporttype_vec_t *types,const wasm_extern_vec_t *v,const char *n){
 for(size_t i=0;i<v->size;i++)if(eq(wasm_exporttype_name(types->data[i]),n))return v->data[i];
 fprintf(stderr,"missing export %s\n",n);abort();
}
static uint64_t call(wasm_func_t *f,int arg,uint32_t n,int result){
 wasm_val_t av[1]={{.kind=WASM_I32,.of.i32=(int32_t)n}},rv[1]={{.kind=result==2?WASM_I64:WASM_I32}};
 wasm_val_vec_t a={arg,av},r={result?1:0,rv};
#ifdef USE_WAMR
 a.num_elems=arg;a.size_of_elem=sizeof(wasm_val_t);r.num_elems=result?1:0;r.size_of_elem=sizeof(wasm_val_t);
#endif
 wasm_trap_t *t=wasm_func_call(f,&a,&r);
 if(t){wasm_message_t msg;wasm_trap_message(t,&msg);fprintf(stderr,"TRAP %.*s\n",(int)msg.size,msg.data);abort();}
 return result==2?(uint64_t)rv[0].of.i64:result?(uint32_t)rv[0].of.i32:0;
}
static int order(const void *a,const void *b){double x=*(const double*)a,y=*(const double*)b;return (x>y)-(x<y);}
static int run(const char *file){
 wasm_engine_t *engine=wasm_engine_new();check(engine!=NULL,"engine");Context ctx={0};ctx.store=wasm_store_new(engine);
 FILE *f=fopen(file,"rb");check(f!=NULL,"open guest");fseek(f,0,SEEK_END);long len=ftell(f);rewind(f);check(len>0,"guest size");
 wasm_byte_vec_t bin;wasm_byte_vec_new_uninitialized(&bin,len);check(fread(bin.data,1,len,f)==(size_t)len,"read");fclose(f);
 #ifdef USE_WAMR
 bin.num_elems=bin.size;
#endif
 wasm_module_t *m=wasm_module_new(ctx.store,&bin);check(m!=NULL,"module load");
 wasm_importtype_vec_t it;wasm_module_imports(m,&it);wasm_extern_vec_t imports;wasm_extern_vec_new_uninitialized(&imports,it.size);
 Binding *bindings=calloc(it.size,sizeof(*bindings));unsigned masks=0;
 for(size_t i=0;i<it.size;i++){
  const wasm_importtype_t *t=it.data[i];const wasm_name_t *mn=wasm_importtype_module(t),*fn=wasm_importtype_name(t);
  if(!eq(mn,IMPORT_MODULE))fprintf(stderr,"unexpected module %.*s\n",(int)mn->size,mn->data);
  check(eq(mn,IMPORT_MODULE),"import namespace");
  const Desc *d=lookup(fn);if(!d)fprintf(stderr,"unexpected function %.*s\n",(int)fn->size,fn->data);check(d!=NULL,"unknown function");
  check(!(masks&(1u<<d->op)),"duplicate import");masks|=1u<<d->op;
  const wasm_functype_t *ft=wasm_externtype_as_functype_const(wasm_importtype_type(t));check(ft!=NULL,"function type");
  const wasm_valtype_vec_t *p=wasm_functype_params(ft),*r=wasm_functype_results(ft);
  check(p->size==d->np&&r->size==d->nr,"generated signature arity");
  for(size_t j=0;j<p->size;j++)check(wasm_valtype_kind(p->data[j])==d->params[j],"parameter type");
  for(size_t j=0;j<r->size;j++)check(wasm_valtype_kind(r->data[j])==d->results[j],"result type");
  bindings[i]=(Binding){&ctx,d};wasm_func_t *hf=wasm_func_new_with_env(ctx.store,ft,dispatch,&bindings[i],NULL);check(hf!=NULL,"new import");imports.data[i]=wasm_func_as_extern(hf);
 }
 check(it.size==sizeof(descs)/sizeof(*descs),"all WIT imports present");
 printf("PASS_CORE_SIGNATURES imports=%zu\n",it.size);fflush(stdout);
 wasm_trap_t *trap=NULL;
#ifdef USE_WAMR
 imports.num_elems=imports.size;
 wasm_instance_t *inst=wasm_instance_new_with_args(ctx.store,m,&imports,&trap,512*1024,0);
#else
 wasm_instance_t *inst=wasm_instance_new(ctx.store,m,&imports,&trap);
#endif
 if(trap){wasm_message_t msg;wasm_trap_message(trap,&msg);fprintf(stderr,"INSTANTIATION: %.*s\n",(int)msg.size,msg.data);}
 check(inst!=NULL&&!trap,"instantiate");
 wasm_exporttype_vec_t et;wasm_module_exports(m,&et);wasm_extern_vec_t ev;wasm_instance_exports(inst,&ev);
 #define FN(n) wasm_extern_as_func(export_named(&et,&ev,n))
 ctx.mem=wasm_extern_as_memory(export_named(&et,&ev,"memory"));ctx.realloc_fn=FN("cabi_realloc");
 wasm_func_t *verify=FN("verify"),*bench=FN("bench"),*complex=FN("bench-complex"),*start=FN("task-start"),*poll=FN("task-poll"),*cancel=FN("task-cancel"),*drop=FN("task-drop");
 check(call(verify,0,0,1)==12&&ctx.active==0,"guest verify");printf("PASS_CORE_VERIFY count=12 active=%u\n",ctx.active);fflush(stdout);
 for(int expected=1;expected<=2;expected++){check(call(start,0,0,1)==0,"task start");if(expected==2)call(cancel,0,0,0);uint32_t s=0;for(int i=0;i<1000&&!s;i++){s=call(poll,0,0,1);if(!s)sleep_ms(2);}check(s==expected,"task state");call(drop,0,0,0);check(ctx.active==0,"task cleanup");}
 printf("PASS_CORE_TASKS completion=1 cancellation=2 active=0\n");fflush(stdout);
 for(int k=0;k<2;k++){uint32_t n=k?20000:100000;double samples[7];for(int j=0;j<8;j++){uint64_t st=nanos();uint64_t result=call(k?complex:bench,1,n,2);double ns=(double)(nanos()-st)/n;uint64_t want=(uint64_t)n*(k?strlen(sqlite3_libversion()):sqlite3_libversion_number());check(result==want,"benchmark checksum");if(j)samples[j-1]=ns;}
  qsort(samples,7,sizeof(double),order);printf("PASS_CORE_BENCH complex=%d ns=%.3f min=%.3f max=%.3f n=%u\n",k,samples[3],samples[0],samples[6],n);fflush(stdout);}
 /* Same-run native business-call baseline; no guest memory/allocator. */
 for(int k=0;k<2;k++){uint32_t n=k?20000:100000;double samples[7];const Desc *d=&descs[k?OP_SQLITE3_LIBVERSION:OP_SQLITE3_LIBVERSION_NUMBER];Value (*volatile invoke)(Context*,const Desc*,Value*)=provider;
  for(int j=0;j<8;j++){uint64_t st=nanos(),sum=0;for(uint32_t q=0;q<n;q++){Value v=invoke(&ctx,d,NULL);sum+=k?v.len:v.a;}double ns=(double)(nanos()-st)/n;check(sum==(uint64_t)n*(k?strlen(sqlite3_libversion()):sqlite3_libversion_number()),"native checksum");if(j)samples[j-1]=ns;}
  qsort(samples,7,sizeof(double),order);printf("PASS_DIRECT_BENCH complex=%d ns=%.3f\n",k,samples[3]);}
 printf("PASS_CORE_ALL bytes=%ld memory=%zu active=%u\n",len,wasm_memory_data_size(ctx.mem),ctx.active);fflush(stdout);
 /* Process exit handles runtime teardown; explicit guest resource cleanup above. */
 return 0;
}
int main(int argc,char **argv){check(argc==2,"usage: runner core.wasm|core.aot");return run(argv[1]);}
