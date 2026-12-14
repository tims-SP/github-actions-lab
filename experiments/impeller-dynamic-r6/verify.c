#include <X11/Xlib.h>
#include <X11/Xutil.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <string.h>
static int near(unsigned long got,unsigned int want){return abs((int)((got>>16)&255)-(int)((want>>16)&255))<=3&&abs((int)((got>>8)&255)-(int)((want>>8)&255))<=3&&abs((int)(got&255)-(int)(want&255))<=3;}
int main(int argc,char**argv){
 if(argc!=4)return 2;int w=atoi(argv[1]),h=atoi(argv[2]);FILE*f=fopen(argv[3],"rb");if(!f)return 3;size_t bytes=(size_t)w*h*3;unsigned char*expected=malloc(bytes);if(!expected||fread(expected,1,bytes,f)!=bytes||fgetc(f)!=EOF)return 4;fclose(f);
 Display*d=XOpenDisplay(NULL);if(!d)return 5;Window root=DefaultRootWindow(d),parent,*children=NULL,found=0;unsigned int num=0;
 for(int tries=0;tries<60&&!found;tries++){if(XQueryTree(d,root,&root,&parent,&children,&num)){for(unsigned int i=0;i<num;i++){char*name=NULL;XWindowAttributes a;if(XFetchName(d,children[i],&name)&&name){if(strstr(name,"cavetto-direct")&&XGetWindowAttributes(d,children[i],&a)&&a.map_state==IsViewable&&a.width==w&&a.height==h)found=children[i];XFree(name);}}if(children)XFree(children);}if(!found)usleep(50000);}
 if(!found)return 6;
 XImage*im=NULL;unsigned long marker=0;for(int tries=0;tries<80;tries++){im=XGetImage(d,found,0,0,w,h,AllPlanes,ZPixmap);if(!im){usleep(50000);continue;}marker=XGetPixel(im,1,1)&0xffffff;if(near(marker,0x12d34f))break;XDestroyImage(im);im=NULL;usleep(50000);}
 if(!im){fprintf(stderr,"missing terminal frame marker %06lx\n",marker);return 7;}
 size_t bad=0;int max_delta=0;for(int y=0;y<h;y++)for(int x=0;x<w;x++){
  size_t i=((size_t)y*w+x)*3;unsigned int want=((unsigned int)expected[i]<<16)|((unsigned int)expected[i+1]<<8)|expected[i+2];unsigned long got=XGetPixel(im,x,y)&0xffffff;
  for(int ch=0;ch<3;ch++){int k=abs((int)((got>>(8*(2-ch)))&255)-(int)expected[i+ch]);if(k>max_delta)max_delta=k;}
  if(!near(got,want)){if(bad<10)fprintf(stderr,"pixel difference at (%d,%d) actual=%06lx expected=%06x\n",x,y,got,want);bad++;}
 }
 printf("DYN_PIXEL_VERIFY %dx%d pixels=%zu failures=%zu max_channel_delta=%d marker=%06lx tolerance=3 (external AFTER timing)\n",w,h,(size_t)w*h,bad,max_delta,marker);
 XDestroyImage(im);XCloseDisplay(d);free(expected);return bad?8:0;
}
