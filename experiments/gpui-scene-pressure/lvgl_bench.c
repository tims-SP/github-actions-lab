#include "lvgl.h"
#include "src/draw/lv_image_decoder_private.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <time.h>
static int W,H,N;
static uint8_t *fb,*last;
static int32_t *positions;
static lv_image_dsc_t glyph,path,*active;
static uint64_t opens,aliases,copy_calls,copy_bytes,flushes;
static const char *names[]={"glyph64","glyph256","glyph1024","path8","path32","transform1024","layout64","layout256","layout1024"};
lv_result_t __real_lv_image_decoder_open(lv_image_decoder_dsc_t *,const void *,const lv_image_decoder_args_t *);
lv_result_t __wrap_lv_image_decoder_open(lv_image_decoder_dsc_t *d,const void *s,const lv_image_decoder_args_t *a){
 lv_result_t result=__real_lv_image_decoder_open(d,s,a);
 if((s==&glyph||s==&path)&&result==LV_RESULT_OK){opens++;if(d->decoded&&d->decoded->data==((const lv_image_dsc_t*)s)->data)aliases++;}
 return result;
}
static int is_source(const lv_draw_buf_t *b){return b&&(b->data==glyph.data||b->data==path.data);}
void __real_lv_draw_buf_copy(lv_draw_buf_t *,const lv_area_t *,const lv_draw_buf_t *,const lv_area_t *);
void __wrap_lv_draw_buf_copy(lv_draw_buf_t *d,const lv_area_t *da,const lv_draw_buf_t *s,const lv_area_t *sa){
 if(is_source(s)){copy_calls++;copy_bytes+=s->data_size;}
 __real_lv_draw_buf_copy(d,da,s,sa);
}
lv_draw_buf_t *__real_lv_draw_buf_dup_ex(const lv_draw_buf_handlers_t *,const lv_draw_buf_t *);
lv_draw_buf_t *__wrap_lv_draw_buf_dup_ex(const lv_draw_buf_handlers_t *h,const lv_draw_buf_t *s){
 if(is_source(s)){copy_calls++;copy_bytes+=s->data_size;}
 return __real_lv_draw_buf_dup_ex(h,s);
}
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec*1000.+t.tv_nsec/1e6;}
static uint32_t read32(FILE *f){uint8_t b[4];assert(fread(b,1,4,f)==4);return b[0]|((uint32_t)b[1]<<8)|((uint32_t)b[2]<<16)|((uint32_t)b[3]<<24);}
static void flush(lv_display_t *d,const lv_area_t *a,uint8_t *p){assert(a->x1==0&&a->y1==0&&a->x2==W-1&&a->y2==H-1);last=p;flushes++;lv_display_flush_ready(d);}
static void draw(lv_event_t *e){lv_layer_t *l=lv_event_get_layer(e);lv_draw_image_dsc_t d;lv_draw_image_dsc_init(&d);d.src=active;d.recolor=lv_color_white();d.recolor_opa=LV_OPA_COVER;d.opa=LV_OPA_COVER;
 for(int i=0;i<N;i++){int x=positions[2*i],y=positions[2*i+1];lv_area_t a={x,y,x+(int)active->header.w-1,y+(int)active->header.h-1};lv_draw_image(l,&d,&a);}}
static void init_img(lv_image_dsc_t *d,const char *file,int w,int h){FILE *f=fopen(file,"rb");assert(f);size_t n=(size_t)w*h;uint8_t *p=malloc(n);assert(p&&fread(p,1,n,f)==n);fclose(f);
 d->header.magic=LV_IMAGE_HEADER_MAGIC;d->header.cf=LV_COLOR_FORMAT_A8;d->header.w=w;d->header.h=h;d->header.stride=w;d->data_size=n;d->data=p;}
int main(int argc,char **argv){
 assert(argc==2);char p[4096];int gw,gh;snprintf(p,sizeof(p),"%s/glyph-size.txt",argv[1]);FILE *f=fopen(p,"r");assert(f&&fscanf(f,"%d %d",&gw,&gh)==2);fclose(f);
 snprintf(p,sizeof(p),"%s/glyph.a8",argv[1]);init_img(&glyph,p,gw,gh);snprintf(p,sizeof(p),"%s/path.a8",argv[1]);init_img(&path,p,48,48);
 snprintf(p,sizeof(p),"%s/frames.bin",argv[1]);f=fopen(p,"rb");assert(f);
 W=read32(f);H=read32(f);int warm=read32(f),frames=read32(f),cases=read32(f);assert(cases==9);
 lv_init();fb=malloc((size_t)W*H*4);assert(fb);
 lv_display_t *disp=lv_display_create(W,H);assert(disp);lv_display_set_color_format(disp,LV_COLOR_FORMAT_ARGB8888);lv_display_set_buffers(disp,fb,NULL,(uint32_t)W*H*4,LV_DISPLAY_RENDER_MODE_FULL);lv_display_set_flush_cb(disp,flush);
 lv_obj_t *screen=lv_display_get_screen_active(disp);lv_obj_remove_style_all(screen);lv_obj_set_style_bg_color(screen,lv_color_black(),0);lv_obj_set_style_bg_opa(screen,LV_OPA_COVER,0);lv_obj_add_event_cb(screen,draw,LV_EVENT_DRAW_POST,NULL);
 snprintf(p,sizeof(p),"%s/lvgl.csv",argv[1]);FILE *csv=fopen(p,"w");assert(csv);fprintf(csv,"case,frame,render_ms,decoder_opens,source_aliases,source_copy_calls,source_copy_bytes,flushes\n");
 for(int k=0;k<cases;k++){uint32_t id=read32(f);N=read32(f);uint32_t mode=read32(f);assert(id==(uint32_t)k);active=mode==1?&path:&glyph;positions=malloc((size_t)N*2*sizeof(int32_t));assert(positions);
 for(int frame=0;frame<warm+frames;frame++){for(int i=0;i<N*2;i++)positions[i]=(int32_t)read32(f);
   uint64_t o=opens,a=aliases,c=copy_calls,b=copy_bytes,fl=flushes;double t=now();lv_obj_invalidate(screen);lv_tick_inc(20);lv_refr_now(disp);double elapsed=now()-t;
   assert(flushes>fl&&last==fb);if(frame>=warm){fprintf(csv,"%s,%d,%.6f,%llu,%llu,%llu,%llu,%llu\n",names[id],frame,elapsed,(unsigned long long)(opens-o),(unsigned long long)(aliases-a),(unsigned long long)(copy_calls-c),(unsigned long long)(copy_bytes-b),(unsigned long long)(flushes-fl));}
 }
 snprintf(p,sizeof(p),"%s/lvgl-%s.rgba",argv[1],names[id]);FILE *img=fopen(p,"wb");assert(img);fwrite(last,1,(size_t)W*H*4,img);fclose(img);printf("LVGL %s n=%d cumulative decoder=%llu alias=%llu copies=%llu bytes=%llu\n",names[id],N,(unsigned long long)opens,(unsigned long long)aliases,(unsigned long long)copy_calls,(unsigned long long)copy_bytes);free(positions);positions=NULL;
 }
 fclose(csv);fclose(f);assert(opens>0&&aliases==opens&&copy_calls==0);lv_display_delete(disp);free(fb);free((void*)glyph.data);free((void*)path.data);return 0;
}
