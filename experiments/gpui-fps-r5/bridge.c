#define _GNU_SOURCE
#include <X11/Xlib.h>
#include <X11/Xutil.h>
#include <X11/extensions/XShm.h>
#include <sys/ipc.h>
#include <sys/shm.h>
#include <sys/resource.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <math.h>
#include <assert.h>
#include <errno.h>
static Display *d; static Window win; static GC gc; static XImage *im; static XShmSegmentInfo sh;
static uint8_t *stage; static int32_t *rects;
static int W,H,N,FPS,SLOTS,next_slot,cur_tick,drawn,late,verified,armed;
static int64_t origin,due,begin_frame,last_end;
static double period,copy_ms,present_ms;
static uint64_t copy_bytes;
static FILE* frames,*cases;
static unsigned long rss_kib(void){FILE*f=fopen("/proc/self/status","r");char b[256];unsigned long r=0;while(f&&fgets(b,sizeof b,f))if(sscanf(b,"VmRSS: %lu",&r)==1)break;if(f)fclose(f);return r;}
static int64_t ns(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return (int64_t)t.tv_sec*1000000000ll+t.tv_nsec;}
static void sleep_until(int64_t t){struct timespec s={t/1000000000ll,t%1000000000ll};while(clock_nanosleep(CLOCK_MONOTONIC,TIMER_ABSTIME,&s,0)==EINTR);}
static void initfiles(void){if(frames)return;char p[4096];const char* dir=getenv("R5_DIR"),*engine=getenv("R5_ENGINE");assert(dir&&engine);
 snprintf(p,sizeof p,"%s/%s-frames.csv",dir,engine);frames=fopen(p,"w");assert(frames);
 fprintf(frames,"width,height,primitives,target,slot,start_ns,complete_ns,frame_ms,record_ms,render_ms,readback_ms,copy_ms,present_ms,explicit_copy_bytes,backend_upload_bytes,scene_records,deadline_miss,screen_verified\n");
 snprintf(p,sizeof p,"%s/%s-cases.csv",dir,engine);cases=fopen(p,"w");assert(cases);
 fprintf(cases,"width,height,primitives,target,slots,ack_frames,missed_slots,deadline_misses,elapsed_ms,actual_fps,rss_kib,peak_rss_kib,layout_passes,verified_frames,window_buffer_bytes\n");}
int r5_begin(int w,int h,int n,int fps,int slots){initfiles();W=w;H=h;N=n;FPS=fps;SLOTS=slots;armed=0;
 d=XOpenDisplay(NULL);if(!d)return -1;int sc=DefaultScreen(d);if(!XShmQueryExtension(d))return -2;
 win=XCreateSimpleWindow(d,RootWindow(d,sc),0,0,W,H,0,0,0);XStoreName(d,win,"Cavetto R5 actual virtual presentation");gc=XCreateGC(d,win,0,NULL);XMapRaised(d,win);XSync(d,False);
 im=XShmCreateImage(d,DefaultVisual(d,sc),DefaultDepth(d,sc),ZPixmap,NULL,&sh,W,H);if(!im||im->bits_per_pixel!=32||im->bytes_per_line!=4*W||im->red_mask!=0xff0000||im->green_mask!=0xff00||im->blue_mask!=0xff)return -3;
 sh.shmid=shmget(IPC_PRIVATE,(size_t)im->bytes_per_line*H,IPC_CREAT|0600);if(sh.shmid<0)return -4;
 sh.shmaddr=im->data=shmat(sh.shmid,0,0);if(sh.shmaddr==(char*)-1)return -5;sh.readOnly=False;
 if(!XShmAttach(d,&sh))return -6;XSync(d,False);shmctl(sh.shmid,IPC_RMID,0);
 memset(im->data,0,(size_t)W*H*4);rects=malloc((size_t)N*5*sizeof(int32_t));assert(rects);
 int cols=(int)ceil(sqrt((double)N*W/H)),rows=(N+cols-1)/cols;
 for(int i=0;i<N;i++){int col=i%cols,row=i/cols;int x=9+col*(W-18)/cols,y=9+row*(H-18)/rows;int x2=9+(col+1)*(W-18)/cols,y2=9+(row+1)*(H-18)/rows;int32_t *r=rects+5*i;r[0]=x;r[1]=y;r[2]=x2-x-2;r[3]=y2-y-2;r[4]=i%6;}
 return 0;}
int32_t*r5_rects(void){return rects;}
uint8_t*r5_framebuffer(void){return (uint8_t*)im->data;}
uint8_t*r5_staging(void){if(!stage){stage=malloc((size_t)W*H*4);assert(stage);}return stage;}
void r5_arm(void){origin=ns();period=FPS?1000000000.0/FPS:0;next_slot=drawn=late=verified=0;armed=1;last_end=origin;}
int r5_next(void){if(next_slot>=SLOTS)return -1;
 if(FPS){int64_t t=ns();int actual=(int)((t-origin)/period);if(actual>next_slot)next_slot=actual;if(next_slot>=SLOTS)return -1;due=origin+(int64_t)(next_slot*period);sleep_until(due);}
 else due=ns();
 cur_tick=next_slot++;begin_frame=ns();return cur_tick;}
static const uint32_t palette[]={0xff0000,0x00ff00,0x0000ff,0xffff00,0xff00ff,0x00ffff};
static void present(int tick){int64_t t=ns();XShmPutImage(d,win,gc,im,0,0,0,0,W,H,False);XSync(d,False);
 if(!armed||tick%16==0||tick==SLOTS-1){XImage* pixel=XGetImage(d,win,1,1,1,1,AllPlanes,ZPixmap);assert(pixel);unsigned long v=XGetPixel(pixel,0,0)&0xffffff;XDestroyImage(pixel);if(v!=palette[tick%6]){fprintf(stderr,"X11 marker mismatch slot=%d pixel=%06lx expected=%06x\n",tick,v,palette[tick%6]);abort();}if(armed)verified++;}
 last_end=ns();present_ms=(last_end-t)/1e6;}
void r5_present_rgba(const uint8_t*p,int tick){int64_t t=ns();uint8_t *o=(uint8_t*)im->data;size_t z=(size_t)W*H;for(size_t i=0;i<z;i++){o[4*i]=p[4*i+2];o[4*i+1]=p[4*i+1];o[4*i+2]=p[4*i];o[4*i+3]=0;}copy_ms=(ns()-t)/1e6;copy_bytes=z*4;present(tick);}
void r5_present_bgra(int tick){copy_ms=0;copy_bytes=0;present(tick);}
void r5_row(double record,double render,double readback,uint64_t upload,uint64_t extra_copy,int records){assert(armed);drawn++;int miss=FPS&&last_end>due+(int64_t)period;late+=miss;fprintf(frames,"%d,%d,%d,%d,%d,%lld,%lld,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%llu,%llu,%d,%d,%d\n",W,H,N,FPS,cur_tick,(long long)(begin_frame-origin),(long long)(last_end-origin),(last_end-begin_frame)/1e6,record,render,readback,copy_ms,present_ms,(unsigned long long)(copy_bytes+extra_copy),(unsigned long long)upload,records,miss,(cur_tick%16==0||cur_tick==SLOTS-1));}
void r5_end(void){assert(drawn>0);int64_t end=last_end;if(FPS){int64_t scheduled=origin+(int64_t)(SLOTS*period);if(end<scheduled){sleep_until(scheduled);end=scheduled;}}
 struct rusage r;getrusage(RUSAGE_SELF,&r);double elapsed=(end-origin)/1e6;fprintf(cases,"%d,%d,%d,%d,%d,%d,%d,%d,%.6f,%.6f,%lu,%ld,1,%d,%llu\n",W,H,N,FPS,SLOTS,drawn,FPS?SLOTS-drawn:0,late,elapsed,1000.*drawn/elapsed,rss_kib(),r.ru_maxrss,verified,(unsigned long long)W*H*4);fflush(cases);fflush(frames);printf("R5 %dx%d n=%d target=%d ack=%d fps=%.2f missed=%d late=%d rss=%lu\n",W,H,N,FPS,drawn,1000.*drawn/elapsed,FPS?SLOTS-drawn:0,late,rss_kib());fflush(stdout);
 XShmDetach(d,&sh);XSync(d,False);im->data=NULL;XDestroyImage(im);shmdt(sh.shmaddr);XFreeGC(d,gc);XDestroyWindow(d,win);XCloseDisplay(d);free(rects);free(stage);stage=NULL;rects=NULL;d=NULL;im=NULL;}
