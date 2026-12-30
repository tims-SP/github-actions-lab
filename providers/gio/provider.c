#include "../ops.h"
#include <gio/gio.h>
#include <gio/gunixinputstream.h>
#include <unistd.h>
#include <stdlib.h>
#include <assert.h>
#include <string.h>
enum {S=1,B=2,T=3};
typedef struct {int type; guint source; GCancellable* c; GFileInfo* info; gulong signal; guint count; GInputStream* stream; int writer; guint status;} Slot;
static GHashTable* table;
static guint next=1;
static GThread* owner;
static Slot* get(guint i){Slot* p=g_hash_table_lookup(table,GUINT_TO_POINTER(i));assert(p);return p;}
static guint add(Slot* p){guint id=next++;g_hash_table_insert(table,GUINT_TO_POINTER(id),p);return id;}
static void notify(GCancellable* c,gpointer u){(void)c;((Slot*)u)->count++;}
static void done(GObject* obj,GAsyncResult* result,gpointer u){
 Slot* p=u;GError* e=NULL;
 GBytes* b=g_input_stream_read_bytes_finish(G_INPUT_STREAM(obj),result,&e);
 if(b){gsize n=0;const char* s=g_bytes_get_data(b,&n);p->status=(n==7&&!memcmp(s,"cavetto",7))?1:3;g_bytes_unref(b);}
 else {p->status=g_error_matches(e,G_IO_ERROR,G_IO_ERROR_CANCELLED)?2:3;g_clear_error(&e);}
}
static guint count(guint id){GHashTableIter it;gpointer k,v;guint n=0;g_hash_table_iter_init(&it,table);while(g_hash_table_iter_next(&it,&k,&v)){Slot* p=v;if(p->type==B&&p->source==id)n+=p->count;}return n;}
uint64_t cav_dispatch(uint32_t op,uint32_t a){
 if(!table){table=g_hash_table_new(g_direct_hash,g_direct_equal);owner=g_thread_self();}
 if(op==OWNER)return g_thread_self()==owner;
 assert(g_thread_self()==owner);
 if(op==ACTIVE)return g_hash_table_size(table);
 if(op==OPEN){Slot* p=g_new0(Slot,1);p->type=S;p->c=g_cancellable_new();p->info=g_file_info_new();g_file_info_set_size(p->info,7);return add(p);}
 if(op==START){int f[2];assert(pipe(f)==0);Slot* p=g_new0(Slot,1);p->type=T;p->c=g_cancellable_new();p->writer=f[1];p->stream=g_unix_input_stream_new(f[0],TRUE);g_input_stream_read_bytes_async(p->stream,7,G_PRIORITY_DEFAULT,p->c,done,p);return add(p);}
 Slot* p=get(a);
 switch(op){
 case VALUE:return g_file_info_get_size(p->info);
 case STAMP:return g_get_monotonic_time();
 case SUB:{Slot* b=g_new0(Slot,1);b->type=B;b->source=a;b->c=g_object_ref(p->c);g_cancellable_reset(b->c);b->signal=g_cancellable_connect(b->c,G_CALLBACK(notify),b,NULL);return add(b);}
 case EMIT:{guint before=count(a);g_cancellable_reset(p->c);g_cancellable_cancel(p->c);return count(a)-before;}
 case SUB_COUNT:return p->count;
 case POLL:while(g_main_context_iteration(NULL,FALSE));return p->status;
 case TRIGGER:assert(write(p->writer,"cavetto",7)==7);return 0;
 case CANCEL:g_cancellable_cancel(p->c);return 0;
 case DROP:
   if(p->type==B)g_cancellable_disconnect(p->c,p->signal);
   if(p->type==T){if(!p->status){g_cancellable_cancel(p->c);while(!p->status)g_main_context_iteration(NULL,TRUE);}close(p->writer);g_object_unref(p->stream);}
   if(p->info)g_object_unref(p->info);g_object_unref(p->c);g_hash_table_remove(table,GUINT_TO_POINTER(a));g_free(p);return 0;
 default:abort();
 }
}
