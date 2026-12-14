#version 450
// GPUI WGPU winding/coverage port; Slug algorithm Copyright 2017 Eric Lengyel, MIT.
layout(location=0) flat in uvec4 v_header;
layout(location=1) flat in vec2 v_reference;
layout(location=2) flat in vec4 v_box;
layout(location=3) flat in vec4 v_color;
layout(location=4) flat in uint v_even_odd;
layout(location=0) out vec4 frag_color;
#if defined(IMPELLER_TARGET_VULKAN)
layout(std140) uniform CurveData { vec4 words[1024]; } curve_data;
layout(std140) uniform PathOffsets { uvec4 bases; } path_offsets;
vec4 curve(uint n){return curve_data.words[n-path_offsets.bases.y];}
float sat(float x){return clamp(x,0.0,1.0);}
float root(float a,float b,float c,float dir){float d=b+dir*sqrt(max(b*b-4.0*a*c,0.0));return d==0.0?0.0:sat(-2.0*c/d);}
void wind(vec2 p0,vec2 p1,vec2 a,vec2 b,float sign,vec2 center,inout vec2 winding,inout vec2 weight){
 float minx=min(p0.x,p1.x),maxx=max(p0.x,p1.x);
 if(p0.y<=center.y&&center.y<p1.y){if(maxx<=center.x-.5)winding.x+=sign;else{float t=root(a.y,b.y,p0.y-center.y,1.0),x=(a.x*t+b.x)*t+p0.x,d=center.x-x;winding.x+=sign*sat(d+.5);weight.x=max(weight.x,sat(1.0-2.0*abs(d)));}}
 if(minx<=center.x&&center.x<maxx){float dir=p1.x>p0.x?1.0:-1.0;if(p1.y<=center.y-.5)winding.y-=sign*dir;else if(p0.y<center.y+.5){float t=root(a.x,b.x,p0.x-center.x,dir),y=(a.y*t+b.y)*t+p0.y,d=center.y-y;winding.y-=sign*dir*sat(d+.5);weight.y=max(weight.y,sat(1.0-2.0*abs(d)));}}
}
void endpoint(vec2 ep,float step,vec2 ref,vec2 center,inout vec2 winding){if(ep.x<=ref.x)winding.x-=step*(float(ep.y<=center.y)-float(ep.y<=ref.y));if(ep.y<=ref.y&&ep.x<=center.x)winding.y+=step;}

void main(){
 vec2 center=floor(gl_FragCoord.xy)+.5;
 float coverage=1.0;
 if(!any(lessThan(center,v_box.xy))&&!any(greaterThan(center,v_box.zw))){
 vec2 winding=vec2(float(int(v_header.w))),weight=vec2(0);
 for(uint i=0u;i<v_header.z;i++){
  uint index=v_header.y+i,j=(index*5u)>>1u;bool odd=(index&1u)!=0u;
  vec4 a0=curve(j),a1=curve(j+1u);
  vec2 p0=odd?a0.zw:a0.xy,p1=odd?a1.xy:a0.zw;
  if(min(p0.x,p1.x)>=center.x+.5)break;
  if(p0.y<center.y+.5){
   vec4 a2=curve(j+2u);
   vec2 a=odd?a1.zw:a1.xy,b=odd?a2.xy:a1.zw;float sign=odd?a2.z:a2.x;
   wind(p0,p1,a,b,sign,center,winding,weight);
   endpoint(p0,sign,v_reference,center,winding);endpoint(p1,-sign,v_reference,center,winding);
  }
 }
 coverage=max(abs(dot(winding,weight))/max(weight.x+weight.y,1.0/65536.0),min(abs(winding.x),abs(winding.y)));
 coverage=v_even_odd!=0u?1.0-abs(1.0-fract(coverage*.5)*2.0):sat(coverage);
 }
 float alpha=v_color.a*coverage;frag_color=vec4(v_color.rgb*alpha,alpha);
}
#else
void main(){frag_color=vec4(1,0,1,1);}
#endif
