// Experimental port of the pinned GPUI path winding fragment coverage.
// Reference Zed 610ea4b8 (Apache-2.0); upstream Slug coverage technique, Eric Lengyel (MIT).
#include <flutter/runtime_effect.glsl>
precision highp float;
uniform vec2 uTextureSize;
uniform vec2 uReference;
uniform vec4 uCurveBox;
uniform float uCurveStart;
uniform float uCurveCount;
uniform float uBackdrop;
uniform float uEvenOdd;
uniform sampler2D uCurves;
out vec4 fragColor;
float sat(float x){return clamp(x,0.0,1.0);}
float readScalar(float i){
 vec2 q=vec2(mod(i,uTextureSize.x),floor(i/uTextureSize.x));
 return texture(uCurves,(q+vec2(0.5))/uTextureSize).r;
}
float root(float a,float b,float c,float d){
 float z=b+d*sqrt(max(b*b-4.0*a*c,0.0));return z==0.0?0.0:sat(-2.0*c/z);
}
void contribution(vec2 p0,vec2 p1,vec2 a,vec2 b,float sign,vec2 center,inout vec2 w,inout vec2 weight){
 float minx=min(p0.x,p1.x),maxx=max(p0.x,p1.x);
 if(p0.y<=center.y&&center.y<p1.y){
  if(maxx<=center.x-0.5)w.x+=sign;
  else{float t=root(a.y,b.y,p0.y-center.y,1.0);float x=(a.x*t+b.x)*t+p0.x;float dis=center.x-x;w.x+=sign*sat(dis+0.5);weight.x=max(weight.x,sat(1.0-2.0*abs(dis)));}
 }
 if(minx<=center.x&&center.x<maxx){
  float d=p1.x>p0.x?1.0:-1.0;
  if(p1.y<=center.y-0.5)w.y-=sign*d;
  else if(p0.y<center.y+0.5){float t=root(a.x,b.x,p0.x-center.x,d);float y=(a.y*t+b.y)*t+p0.y;float dis=center.y-y;w.y-=sign*d*sat(dis+0.5);weight.y=max(weight.y,sat(1.0-2.0*abs(dis)));}
 }
}
void correction(vec2 p,float step,vec2 center,inout vec2 w){
 if(p.x<=uReference.x)w.x-=step*((p.y<=center.y?1.0:0.0)-(p.y<=uReference.y?1.0:0.0));
 if(p.y<=uReference.y&&p.x<=center.x)w.y+=step;
}
void main(){
 vec2 center=floor(FlutterFragCoord().xy)+vec2(0.5);
 if(any(lessThan(center,uCurveBox.xy))||any(greaterThan(center,uCurveBox.zw))){fragColor=vec4(1.0);}else{
 vec2 w=vec2(uBackdrop),weight=vec2(0.0);
 for(int i=0;i<4096;i++){
  if(float(i)>=uCurveCount)break;
  float j=(uCurveStart+float(i))*9.0;
  vec2 p0=vec2(readScalar(j),readScalar(j+1.0)),p1=vec2(readScalar(j+2.0),readScalar(j+3.0));
  if(min(p0.x,p1.x)>=center.x+0.5)break;
  if(p0.y<center.y+0.5){
   vec2 a=vec2(readScalar(j+4.0),readScalar(j+5.0)),b=vec2(readScalar(j+6.0),readScalar(j+7.0));float s=readScalar(j+8.0);
   contribution(p0,p1,a,b,s,center,w,weight);correction(p0,s,center,w);correction(p1,-s,center,w);
  }
 }
 float cov=max(abs(dot(w,weight))/max(weight.x+weight.y,1.0/65536.0),min(abs(w.x),abs(w.y)));
 cov=uEvenOdd>0.5?1.0-abs(1.0-fract(cov*0.5)*2.0):sat(cov);
 fragColor=vec4(cov);
 }
}
