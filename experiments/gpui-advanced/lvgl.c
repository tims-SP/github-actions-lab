#include "lvgl.h"
#include "src/draw/lv_image_decoder_private.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <math.h>
#include <time.h>
#define W 128
#define N (W*W)
static uint8_t rgba[N*4],fb[N*4],mask[64*64],white[64*64*3],*last;
static float scratch[N],src[N],blur[N];
static lv_image_dsc_t image,alpha;
static uint64_t opens,aliases,flushes;
static char name[80];
static double angle,scale,tx,ty,opacity;
static int image_w=128;
lv_result_t __real_lv_image_decoder_open(lv_image_decoder_dsc_t*,const void*,const lv_image_decoder_args_t*);
lv_result_t __wrap_lv_image_decoder_open(lv_image_decoder_dsc_t*d,const void*s,const lv_image_decoder_args_t*a){lv_result_t r=__real_lv_image_decoder_open(d,s,a);if((s==&image||s==&alpha)&&r==LV_RESULT_OK){opens++;if(d->decoded&&d->decoded->data==((const lv_image_dsc_t*)s)->data)aliases++;}return r;}
static int is(const char*s){return !strcmp(name,s);}
static void flush(lv_display_t*d,const lv_area_t*a,uint8_t*p){assert(a->x1==0&&a->y1==0&&a->x2==W-1&&a->y2==W-1);last=p;flushes++;lv_display_flush_ready(d);}
static void rect(lv_layer_t*l,int x,int y,int w,int h,uint32_t col){lv_draw_rect_dsc_t d;lv_draw_rect_dsc_init(&d);d.bg_color=lv_color_hex(col);d.bg_opa=255;lv_area_t a={x,y,x+w-1,y+h-1};lv_draw_rect(l,&d,&a);}
static void draw(lv_event_t*e){
 lv_layer_t*l=lv_event_get_layer(e);lv_draw_image_dsc_t d;lv_draw_image_dsc_init(&d);d.src=&image;d.opa=255;d.antialias=1;
 lv_area_t a={0,0,image_w-1,image_w-1};
 if(is("multiply")){rect(l,0,0,128,128,0xc86432);d.blend_mode=LV_BLEND_MODE_MULTIPLY;a=(lv_area_t){32,32,95,95};}
 if(is("mask")){a=(lv_area_t){32,32,95,95};lv_layer_t *child=lv_draw_layer_create(l,LV_COLOR_FORMAT_ARGB8888,&a);assert(child);rect(child,32,32,64,64,0xffffff);d.src=child;d.bitmap_mask_src=&alpha;d.image_area=a;lv_draw_layer(l,&d,&a);return;}
 if(is("opacity"))d.opa=128;
 if(is("animation")){d.rotation=(int)lround(angle*1800/M_PI);if(d.rotation<0)d.rotation+=3600;d.scale_x=d.scale_y=(int)lround(scale*256);d.pivot=(lv_point_t){0,0};d.opa=(int)lround(opacity*255);int x=lround(tx),y=lround(ty);a=(lv_area_t){x,y,x+127,y+127};}
 lv_draw_image(l,&d,&a);
}
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec*1000.+t.tv_nsec/1e6;}
static int inside(int x,int y,int l,int t,int w,int h){return x>=l&&x<l+w&&y>=t&&y<t+h;}
static int byte(double x){return (int)fmax(0,fmin(255,lround(x)));}
static void pixel(int i,int r,int g,int b,int a){rgba[4*i]=b;rgba[4*i+1]=g;rgba[4*i+2]=r;rgba[4*i+3]=a;}
static double round_cov(int x,int y,double r){double sum=0;for(int j=0;j<4;j++)for(int i=0;i<4;i++){double a=x+(i+.5)/4,b=y+(j+.5)/4;if(a<16||a>=96||b<16||b>=96)continue;double dx=fmax(fmax(16+r-a,a-(96-r)),0),dy=fmax(fmax(16+r-b,b-(96-r)),0);sum+=dx*dx+dy*dy<=r*r;}return sum/16.;}
static uint64_t gaussian(double sigma){int rad=(int)ceil(3*sigma);double kernel[64],norm=0;for(int k=-rad;k<=rad;k++){kernel[k+rad]=exp(-k*k/(2*sigma*sigma));norm+=kernel[k+rad];}for(int k=0;k<2*rad+1;k++)kernel[k]/=norm;
 for(int y=0;y<W;y++)for(int x=0;x<W;x++){double a=0;for(int k=-rad;k<=rad;k++){int xx=x+k;if(xx>=0&&xx<W)a+=src[y*W+xx]*kernel[k+rad];}scratch[y*W+x]=a;}
 for(int y=0;y<W;y++)for(int x=0;x<W;x++){double a=0;for(int k=-rad;k<=rad;k++){int yy=y+k;if(yy>=0&&yy<W)a+=scratch[yy*W+x]*kernel[k+rad];}blur[y*W+x]=a;}
 return 2ull*N*(2*rad+1);
}
static uint64_t prepare(void){uint64_t ops=0;image_w=128;uint8_t*data=rgba;lv_color_format_t cf=LV_COLOR_FORMAT_ARGB8888;int stride=512;
 if(is("mask")){image_w=64;data=white;cf=LV_COLOR_FORMAT_RGB888;stride=192;}
 else if(is("multiply")){image_w=64;stride=256;for(int i=0;i<4096;i++)pixel(i,128,200,240,255);}
 else{
 if(is("content_blur")||is("backdrop_blur")){for(int y=0;y<W;y++)for(int x=0;x<W;x++)src[y*W+x]=is("content_blur")?inside(x,y,32,32,32,48):(x<64);ops=gaussian(is("content_blur")?3:5);}
 for(int y=0;y<W;y++)for(int x=0;x<W;x++){int i=y*W+x;
 if(is("opacity")||is("clip")||is("animation")){int a=inside(x,y,16,16,64,64),b=inside(x,y,32,32,64,64);double cov=is("opacity")?1:round_cov(x,y,is("clip")?20:12);pixel(i,a&&!b?255:0,0,b?255:0,byte((a||b)?255*cov:0));}
 else if(is("screen")){int a=inside(x,y,32,32,64,64);pixel(i,a?228:200,a?222:100,a?243:50,255);}
 else if(is("content_blur")){int v=inside(x,y,96,32,16,48)?255:byte(blur[i]*255);pixel(i,v,v,v,255);}
 else if(is("backdrop_blur")){int a=inside(x,y,40,32,48,64);int v=a?byte(255*blur[i]):(x<64?255:0);pixel(i,v,0,255-v,255);}
 }}
 image.header.magic=LV_IMAGE_HEADER_MAGIC;image.header.cf=cf;image.header.w=image.header.h=image_w;image.header.stride=stride;image.data_size=stride*image_w;image.data=data;
 lv_image_cache_drop(&image);return ops;
}
static unsigned long rss(void){FILE*f=fopen("/proc/self/status","r");char b[256];unsigned long r=0;while(f&&fgets(b,sizeof(b),f))if(sscanf(b,"VmRSS: %lu",&r)==1)break;if(f)fclose(f);return r;}
int main(int argc,char**argv){assert(argc==2);char p[4096];snprintf(p,sizeof(p),"%s/mask.a8",argv[1]);FILE*m=fopen(p,"rb");assert(m&&fread(mask,1,sizeof(mask),m)==sizeof(mask));fclose(m);memset(white,255,sizeof(white));
 snprintf(p,sizeof(p),"%s/frames.csv",argv[1]);FILE*input=fopen(p,"r");assert(input);snprintf(p,sizeof(p),"%s/lvgl.csv",argv[1]);FILE*csv=fopen(p,"w");assert(csv);snprintf(p,sizeof(p),"%s/lvgl.rgba",argv[1]);FILE*out=fopen(p,"wb");assert(out);fprintf(csv,"case,frame,record_ms,render_ms,readback_ms,rss_kib,scene_child_builds,filter_taps,adapter_written_bytes,decoder_opens,aliases\n");
 lv_init();alpha.header.magic=LV_IMAGE_HEADER_MAGIC;alpha.header.cf=LV_COLOR_FORMAT_A8;alpha.header.w=alpha.header.h=64;alpha.header.stride=64;alpha.data_size=sizeof(mask);alpha.data=mask;
 lv_display_t*d=lv_display_create(W,W);lv_display_set_color_format(d,LV_COLOR_FORMAT_ARGB8888);lv_display_set_buffers(d,fb,NULL,sizeof(fb),LV_DISPLAY_RENDER_MODE_FULL);lv_display_set_flush_cb(d,flush);lv_obj_t*s=lv_display_get_screen_active(d);lv_obj_remove_style_all(s);lv_obj_set_style_bg_color(s,lv_color_black(),0);lv_obj_set_style_bg_opa(s,255,0);lv_obj_add_event_cb(s,draw,LV_EVENT_DRAW_POST,NULL);
 char row[256],prev[80]="";int f;fgets(row,sizeof(row),input);while(fgets(row,sizeof(row),input)){assert(sscanf(row,"%79[^,],%d,%lf,%lf,%lf,%lf,%lf",name,&f,&angle,&scale,&tx,&ty,&opacity)==7);double t=now();int builds=strcmp(prev,name)!=0;uint64_t ops=0,bytes=0;if(builds){ops=prepare();bytes=is("mask")?0:image.data_size;strcpy(prev,name);}double record=now()-t;uint64_t o=opens,a=aliases,fl=flushes;t=now();lv_obj_invalidate(s);lv_tick_inc(20);lv_refr_now(d);double render=now()-t;assert(flushes>fl&&last==fb);t=now();uint8_t result[N*4];for(int i=0;i<N;i++){result[4*i]=last[4*i+2];result[4*i+1]=last[4*i+1];result[4*i+2]=last[4*i];result[4*i+3]=255;}double read=now()-t;fwrite(result,1,sizeof(result),out);
 fprintf(csv,"%s,%d,%.6f,%.6f,%.6f,%lu,%d,%llu,%llu,%llu,%llu\n",name,f,record,render,read,rss(),builds,(unsigned long long)ops,(unsigned long long)bytes,(unsigned long long)(opens-o),(unsigned long long)(aliases-a));
 if(f==47)printf("LVGL_ADVANCED %s rss=%lu aliases=%llu/%llu\n",name,rss(),(unsigned long long)aliases,(unsigned long long)opens);
 }fclose(csv);fclose(out);fclose(input);lv_display_delete(d);return 0;}
