#include "lvgl.h"
#include "src/draw/lv_image_decoder_private.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <time.h>
#define W 128
#define H 128
#define N (W*H)
#define WARM 8
#define MEASURE 40
static uint8_t mask[N],fb[N*4],*last;
static lv_image_dsc_t image;
static uint64_t opens,aliases,flushes;
lv_result_t __real_lv_image_decoder_open(lv_image_decoder_dsc_t *,const void *,const lv_image_decoder_args_t *);
lv_result_t __wrap_lv_image_decoder_open(lv_image_decoder_dsc_t *d,const void*s,const lv_image_decoder_args_t*a){lv_result_t r=__real_lv_image_decoder_open(d,s,a);if(s==&image&&r==LV_RESULT_OK){opens++;if(d->decoded&&d->decoded->data==mask)aliases++;}return r;}
static void flush(lv_display_t*d,const lv_area_t*a,uint8_t*p){assert(a->x1==0&&a->y1==0&&a->x2==W-1&&a->y2==H-1);last=p;flushes++;lv_display_flush_ready(d);}
static void draw(lv_event_t*e){lv_draw_image_dsc_t d;lv_draw_image_dsc_init(&d);d.src=&image;d.recolor=lv_color_white();d.recolor_opa=LV_OPA_COVER;d.opa=LV_OPA_COVER;lv_area_t a={0,0,W-1,H-1};lv_draw_image(lv_event_get_layer(e),&d,&a);}
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec*1000.+t.tv_nsec/1e6;}
int main(int argc,char**argv){assert(argc==2);char p[4096];snprintf(p,sizeof(p),"%s/cpu-masks.a8",argv[1]);FILE *m=fopen(p,"rb");assert(m);
 snprintf(p,sizeof(p),"%s/lvgl-path.csv",argv[1]);FILE *csv=fopen(p,"w");assert(csv);fprintf(csv,"case,frame,render_ms,max_error,source_aliases,decoder_opens\n");
 lv_init();image.header.magic=LV_IMAGE_HEADER_MAGIC;image.header.cf=LV_COLOR_FORMAT_A8;image.header.w=W;image.header.h=H;image.header.stride=W;image.data_size=N;image.data=mask;
 lv_display_t*disp=lv_display_create(W,H);assert(disp);lv_display_set_color_format(disp,LV_COLOR_FORMAT_ARGB8888);lv_display_set_buffers(disp,fb,NULL,sizeof(fb),LV_DISPLAY_RENDER_MODE_FULL);lv_display_set_flush_cb(disp,flush);lv_obj_t*s=lv_display_get_screen_active(disp);lv_obj_remove_style_all(s);lv_obj_set_style_bg_color(s,lv_color_black(),0);lv_obj_set_style_bg_opa(s,LV_OPA_COVER,0);lv_obj_add_event_cb(s,draw,LV_EVENT_DRAW_POST,NULL);
 const char*names[]={"quadratic32","cubic64","dashed48","holes_clip32"};
 for(int k=0;k<4;k++){int worst=0;for(int f=0;f<WARM+MEASURE;f++){assert(fread(mask,1,N,m)==N);
 uint64_t a=aliases,o=opens,fl=flushes;double t=now();lv_obj_invalidate(s);lv_tick_inc(20);lv_refr_now(disp);double elapsed=now()-t;
 assert(flushes>fl&&last==fb);int max=0;for(int i=0;i<N;i++){int d=abs((int)last[4*i]-mask[i]);if(d>max)max=d;}if(max>worst)worst=max;
 if(f>=WARM)fprintf(csv,"%s,%d,%.6f,%d,%llu,%llu\n",names[k],f,elapsed,max,(unsigned long long)(aliases-a),(unsigned long long)(opens-o));
 }printf("LVGL_PATH %s max_error=%d\n",names[k],worst);assert(worst<=3);}
 assert(opens==aliases&&opens>0);printf("LVGL_PATH alias=%llu/%llu\n",(unsigned long long)aliases,(unsigned long long)opens);fclose(csv);fclose(m);lv_display_delete(disp);return 0;}
