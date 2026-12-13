#include "lvgl.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <assert.h>
extern int r5_begin(int,int,int,int,int),r5_next(void);
extern int32_t*r5_rects(void);
extern uint8_t*r5_framebuffer(void);
extern void r5_arm(void),r5_present_bgra(int),r5_row(double,double,double,uint64_t,uint64_t,int),r5_end(void);
static int W,H,N,tick;static int32_t*rects;static int flushes;
static const uint32_t palette[]={0xff0000,0x00ff00,0x0000ff,0xffff00,0xff00ff,0x00ffff};
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec*1000.+t.tv_nsec/1e6;}
static void flush(lv_display_t*d,const lv_area_t*a,uint8_t*p){assert(a->x1==0&&a->y1==0&&a->x2==W-1&&a->y2==H-1&&p==r5_framebuffer());flushes++;lv_display_flush_ready(d);}
static void draw(lv_event_t*e){lv_layer_t*l=lv_event_get_layer(e);lv_draw_rect_dsc_t d;lv_draw_rect_dsc_init(&d);d.bg_opa=255;int dx=tick%9-4,dy=tick%7-3;
 for(int i=0;i<N;i++){int32_t*r=rects+5*i;lv_area_t a={r[0]+dx,r[1]+dy,r[0]+dx+r[2]-1,r[1]+dy+r[3]-1};d.bg_color=lv_color_hex(palette[r[4]]);lv_draw_rect(l,&d,&a);}
 d.bg_color=lv_color_hex(palette[tick%6]);lv_area_t a={0,0,3,3};lv_draw_rect(l,&d,&a);
}
static void frame(lv_display_t*d,lv_obj_t*s,int t,int measured){tick=t;double start=now();int before=flushes;
 lv_obj_invalidate(s);lv_tick_inc(20);lv_refr_now(d);double render=now()-start;assert(flushes>before);r5_present_bgra(tick);
 if(measured)r5_row(0,render,0,0,0,1);
}
int main(void){lv_init();int dims[][2]={{800,480},{1280,720},{1920,1080}},counts[]={64,512,4096},rates[]={0,60,120,144};
 for(int i=0;i<3;i++)for(int j=0;j<3;j++)for(int k=0;k<4;k++){
 W=dims[i][0];H=dims[i][1];N=counts[j];int fps=rates[k];assert(r5_begin(W,H,N,fps,fps?144:120)==0);rects=r5_rects();
 lv_display_t*d=lv_display_create(W,H);lv_display_set_color_format(d,LV_COLOR_FORMAT_ARGB8888);lv_display_set_buffers(d,r5_framebuffer(),NULL,(size_t)W*H*4,LV_DISPLAY_RENDER_MODE_FULL);lv_display_set_flush_cb(d,flush);
 lv_obj_t*s=lv_display_get_screen_active(d);lv_obj_remove_style_all(s);lv_obj_set_style_bg_color(s,lv_color_black(),0);lv_obj_set_style_bg_opa(s,255,0);lv_obj_add_event_cb(s,draw,LV_EVENT_DRAW_POST,NULL);
 for(int t=0;t<8;t++)frame(d,s,t,0);r5_arm();for(int t;(t=r5_next())>=0;)frame(d,s,t,1);lv_display_delete(d);r5_end();
 }
 return 0;}