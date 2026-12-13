#include <X11/Xlib.h>
#include <X11/Xutil.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <string.h>
static unsigned int palette[]={0xff0000,0x00ff00,0x0000ff,0xffff00,0xff00ff,0x00ffff};
static int near(unsigned long got,unsigned int want){return abs((int)((got>>16)&255)-(int)((want>>16)&255))<=3&&abs((int)((got>>8)&255)-(int)((want>>8)&255))<=3&&abs((int)(got&255)-(int)(want&255))<=3;}
int main(int argc,char**argv){
 if(argc!=4)return 2;int w=atoi(argv[1]),h=atoi(argv[2]),n=atoi(argv[3]);Display*d=XOpenDisplay(NULL);if(!d)return 3;Window root=DefaultRootWindow(d),parent,*children=NULL,found=0;unsigned int num=0;
 for(int tries=0;tries<60&&!found;tries++){
  if(XQueryTree(d,root,&root,&parent,&children,&num)){
   for(unsigned int i=0;i<num;i++){
    char *name=NULL;XWindowAttributes a;if(XFetchName(d,children[i],&name)&&name){if(strstr(name,"cavetto-direct")&&XGetWindowAttributes(d,children[i],&a)&&a.map_state==IsViewable&&a.width==w&&a.height==h)found=children[i];XFree(name);}
   }if(children)XFree(children);
  }
  if(!found)usleep(50000);
 }
 if(!found){fprintf(stderr,"No mapped named %dx%d Flutter window\n",w,h);return 4;}
 XImage*im=NULL;unsigned long m=0;
 for(int tries=0;tries<40;tries++){
  im=XGetImage(d,found,0,0,w,h,AllPlanes,ZPixmap);if(!im){usleep(50000);continue;}
  m=XGetPixel(im,1,1)&0xffffff;if(near(m,0x12d34f))break;XDestroyImage(im);im=NULL;usleep(50000);
 }
 if(!im){fprintf(stderr,"Missing terminal frame marker, got %06lx\n",m);return 5;}
 int cols=(int)ceil(sqrt((double)n*w/h)),rows=(n+cols-1)/cols,tick=209,dx=tick%9-4,dy=tick%7-3;
 int pass=0,fail=0;
 for(int i=0;i<n;i++){int x=9+(i%cols)*(w-18)/cols,y=9+(i/cols)*(h-18)/rows,x2=9+(i%cols+1)*(w-18)/cols,y2=9+(i/cols+1)*(h-18)/rows;int cx=x+dx+(x2-x-2)/2,cy=y+dy+(y2-y-2)/2;unsigned long px=XGetPixel(im,cx,cy)&0xffffff;if(near(px,palette[i%6]))pass++;else {if(fail<5)fprintf(stderr,"diff rect=%d at %d,%d %06lx != %06x\n",i,cx,cy,px,palette[i%6]);fail++;}}
 printf("DIRECT_PIXEL_VERIFY %dx%d n=%d marker=%06lx rect_centers=%d/%d failures=%d (one external read AFTER timing)\n",w,h,n,m,pass,n,fail);
 XDestroyImage(im);XCloseDisplay(d);return fail?6:0;
}