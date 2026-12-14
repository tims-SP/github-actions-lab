#include <X11/Xlib.h>
#include <X11/Xutil.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <string.h>
static int near(unsigned long got,unsigned int want){return abs((int)((got>>16)&255)-(int)((want>>16)&255))<=3&&abs((int)((got>>8)&255)-(int)((want>>8)&255))<=3&&abs((int)(got&255)-(int)(want&255))<=3;}
int main(int argc,char**argv){
 if(argc!=4)return 2;int w=atoi(argv[1]),h=atoi(argv[2]);FILE*f=fopen(argv[3],"wb");if(!f)return 3;
 Display*d=XOpenDisplay(NULL);if(!d)return 5;Window root=DefaultRootWindow(d),parent,*children=NULL,found=0;unsigned int num=0;
 for(int tries=0;tries<60&&!found;tries++){if(XQueryTree(d,root,&root,&parent,&children,&num)){for(unsigned int i=0;i<num;i++){char*name=NULL;XWindowAttributes a;if(XFetchName(d,children[i],&name)&&name){if(strstr(name,"cavetto-direct")&&XGetWindowAttributes(d,children[i],&a)&&a.map_state==IsViewable&&a.width==w&&a.height==h)found=children[i];XFree(name);}}if(children)XFree(children);}if(!found)usleep(50000);}
 if(!found)return 6;
 XImage*im=NULL;unsigned long marker=0;for(int tries=0;tries<80;tries++){im=XGetImage(d,found,0,0,w,h,AllPlanes,ZPixmap);if(!im){usleep(50000);continue;}marker=XGetPixel(im,1,1)&0xffffff;if(near(marker,0x12d34f))break;XDestroyImage(im);im=NULL;usleep(50000);}
 if(!im){fprintf(stderr,"missing terminal frame marker %06lx\n",marker);return 7;}
 for(int y=0;y<h;y++)for(int x=0;x<w;x++){unsigned long got=XGetPixel(im,x,y)&0xffffff;unsigned char pixel[3]={(got>>16)&255,(got>>8)&255,got&255};if(fwrite(pixel,1,3,f)!=3)return 8;}
 if(fclose(f))return 9;
 printf("R6_RGB_CAPTURE %dx%d pixels=%zu marker=%06lx (external AFTER timing)\n",w,h,(size_t)w*h,marker);
 XDestroyImage(im);XCloseDisplay(d);return 0;
}
