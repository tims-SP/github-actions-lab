#include "lvgl.h"
#include "src/draw/lv_image_decoder_private.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define W 128
#define H 64
static unsigned char fb[W*H*3], capture[W*H*3];
static lv_image_dsc_t image;
static unsigned flushes=0;
static void flush(lv_display_t *d, const lv_area_t *area, uint8_t *pixels) {
  assert(area->x1==0 && area->y1==0 && area->x2==W-1 && area->y2==H-1);
  memcpy(capture,pixels,sizeof(capture)); // capture only, not a source copy
  flushes++;
  lv_display_flush_ready(d);
}
static void draw(lv_event_t *e) {
  lv_layer_t *layer=lv_event_get_layer(e);
  assert(layer);
  lv_draw_image_dsc_t d;
  lv_draw_image_dsc_init(&d); 
  d.src=&image; d.recolor=lv_color_white(); d.recolor_opa=LV_OPA_COVER; d.opa=LV_OPA_COVER;
  for(int x=4;x<=64;x+=60){
    lv_area_t area={x,4,x+(int)image.header.w-1,4+(int)image.header.h-1};
    lv_draw_image(layer,&d,&area);
  }
}
int main(int argc,char **argv) {
  assert(argc==2); char path[4096]; int w,h;
  snprintf(path,sizeof(path),"%s/size.txt",argv[1]); FILE *f=fopen(path,"r"); assert(f&&fscanf(f,"%d %d",&w,&h)==2); fclose(f);
  assert(w>0&&h>0&&w<60&&h<60);
  size_t n=(size_t)w*h; uint8_t *data=malloc(n); assert(data);
  snprintf(path,sizeof(path),"%s/mask.a8",argv[1]); f=fopen(path,"rb");assert(f&&fread(data,1,n,f)==n);fclose(f);
  lv_init();
  image.header.magic=LV_IMAGE_HEADER_MAGIC;image.header.cf=LV_COLOR_FORMAT_A8;image.header.w=w;image.header.h=h;image.header.stride=w;image.data_size=n;image.data=data;
  lv_image_decoder_dsc_t decoder; memset(&decoder,0,sizeof(decoder));
  assert(lv_image_decoder_open(&decoder,&image,NULL)==LV_RESULT_OK);
  int aliased=decoder.decoded && decoder.decoded->data==data;
  printf("LVGL A8 source aliases GPUI buffer: %d\n",aliased);
  lv_image_decoder_close(&decoder); assert(aliased);
  lv_display_t *disp=lv_display_create(W,H); assert(disp);
  lv_display_set_color_format(disp,LV_COLOR_FORMAT_RGB888);
  lv_display_set_buffers(disp,fb,NULL,sizeof(fb),LV_DISPLAY_RENDER_MODE_FULL);
  lv_display_set_flush_cb(disp,flush);
  lv_obj_t *screen=lv_display_get_screen_active(disp);
  lv_obj_remove_style_all(screen);
  lv_obj_set_style_bg_color(screen,lv_color_black(),0);
  lv_obj_set_style_bg_opa(screen,LV_OPA_COVER,0);
  lv_obj_add_event_cb(screen,draw,LV_EVENT_DRAW_POST,NULL);
  lv_obj_invalidate(screen);lv_tick_inc(30);lv_refr_now(disp); assert(flushes>0);
  int maxdiff=0, nonzero=0;
  for(int x=4;x<=64;x+=60)for(int y=0;y<h;y++)for(int col=0;col<w;col++){
    int expected=data[y*w+col]; if(expected>0)nonzero++;
    size_t at=((4+y)*W+x+col)*3;
    for(int k=0;k<3;k++){int d=abs((int)capture[at+k]-expected);if(d>maxdiff)maxdiff=d;}
  }
  printf("LVGL framebuffer: flushes=%u nonzero=%d max_channel_error=%d\n",flushes,nonzero,maxdiff);
  snprintf(path,sizeof(path),"%s/lvgl.json",argv[1]); f=fopen(path,"w");assert(f);
  fprintf(f,"{\"aliased\":%s,\"drawn_sprites\":2,\"flushes\":%u,\"nonzero\":%d,\"max_channel_error\":%d,\"source_bytes\":%zu}\n",aliased?"true":"false",flushes,nonzero,maxdiff,n);fclose(f);
  snprintf(path,sizeof(path),"%s/lvgl.rgb",argv[1]); f=fopen(path,"wb");assert(f);fwrite(capture,1,sizeof(capture),f);fclose(f);
  assert(nonzero>0 && maxdiff<=3);
  lv_display_delete(disp); free(data);
  return 0;
}
