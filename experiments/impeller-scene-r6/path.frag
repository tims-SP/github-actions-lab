#version 450
// GPUI WGPU winding/coverage port; Slug coverage algorithm Copyright 2017 Eric Lengyel, MIT.
layout(location=0) flat in uvec4 v_header;layout(location=1) flat in vec2 v_reference;layout(location=2) flat in vec4 v_box;
layout(location=0) out vec4 frag_color;
// This lab only executes Vulkan. Non-Vulkan branches are intentionally unsupported
// and render diagnostic magenta; no compatibility claim is made for them.
#if defined(IMPELLER_TARGET_VULKAN)
uniform sampler2D paint_data;uniform sampler2D curve_data;
uint unpack_bytes(vec4 c){uvec4 v=uvec4(round(c*255.0));return v.r|(v.g<<8u)|(v.b<<16u)|(v.a<<24u);}
uint paint_word(uint n){return unpack_bytes(texelFetch(paint_data,ivec2(int(n)%1024,int(n)/1024),0));}
uint curve_word(uint n){return unpack_bytes(texelFetch(curve_data,ivec2(int(n)%1024,int(n)/1024),0));}
float cf(uint n){return uintBitsToFloat(curve_word(n));}
float pf(uint n){return uintBitsToFloat(paint_word(n));}
vec2 pp(uint n){return vec2(pf(n),pf(n+1u));}
vec2 cp(uint n){return vec2(cf(n),cf(n+1u));}
float sat(float x){return clamp(x,0.0,1.0);}
vec4 rgba(vec4 hsl){float h=hsl.x*6.0,c=(1.0-abs(2.0*hsl.z-1.0))*hsl.y,x=c*(1.0-abs(mod(h,2.0)-1.0)),m=hsl.z-c*.5;vec3 r;
if(h<1.0)r=vec3(c,x,0);else if(h<2.0)r=vec3(x,c,0);else if(h<3.0)r=vec3(0,c,x);else if(h<4.0)r=vec3(0,x,c);else if(h<5.0)r=vec3(x,0,c);else r=vec3(c,0,x);return vec4(r+vec3(m),hsl.w);}
float root(float a,float b,float c,float dir){float d=b+dir*sqrt(max(b*b-4.0*a*c,0.0));return d==0.0?0.0:sat(-2.0*c/d);}
void wind(vec2 p0,vec2 p1,vec2 a,vec2 b,float sign,vec2 center,inout vec2 winding,inout vec2 weight){
 float minx=min(p0.x,p1.x),maxx=max(p0.x,p1.x);
 if(p0.y<=center.y&&center.y<p1.y){if(maxx<=center.x-.5)winding.x+=sign;else{float t=root(a.y,b.y,p0.y-center.y,1.0),x=(a.x*t+b.x)*t+p0.x,d=center.x-x;winding.x+=sign*sat(d+.5);weight.x=max(weight.x,sat(1.0-2.0*abs(d)));}}
 if(minx<=center.x&&center.x<maxx){float dir=p1.x>p0.x?1.0:-1.0;if(p1.y<=center.y-.5)winding.y-=sign*dir;else if(p0.y<center.y+.5){float t=root(a.x,b.x,p0.x-center.x,dir),y=(a.y*t+b.y)*t+p0.y,d=center.y-y;winding.y-=sign*dir*sat(d+.5);weight.y=max(weight.y,sat(1.0-2.0*abs(d)));}}
}
void endpoint(vec2 ep,float step,vec2 ref,vec2 center,inout vec2 winding){if(ep.x<=ref.x)winding.x-=step*(float(ep.y<=center.y)-float(ep.y<=ref.y));if(ep.y<=ref.y&&ep.x<=center.x)winding.y+=step;}
void main(){
 uint p=v_header.x*28u;vec2 center=floor(gl_FragCoord.xy)+.5;vec2 origin=pp(p+4u),end=origin+pp(p+6u);
 bool clipped=any(lessThan(center,origin))||any(greaterThanEqual(center,end));
 vec4 color=rgba(vec4(pp(p+10u),pp(p+12u)));
 float coverage=1.0;
 if(!any(lessThan(center,v_box.xy))&&!any(greaterThan(center,v_box.zw))){
 vec2 winding=vec2(float(int(v_header.w))),weight=vec2(0);
 for(uint i=0u;i<v_header.z;i++){uint j=(v_header.y+i)*10u;vec2 p0=cp(j),p1=cp(j+2u);
 if(min(p0.x,p1.x)>=center.x+.5)break;
 if(p0.y<center.y+.5){float sign=cf(j+8u);wind(p0,p1,cp(j+4u),cp(j+6u),sign,center,winding,weight);endpoint(p0,sign,v_reference,center,winding);endpoint(p1,-sign,v_reference,center,winding);}}
 coverage=max(abs(dot(winding,weight))/max(weight.x+weight.y,1.0/65536.0),min(abs(winding.x),abs(winding.y)));
 coverage=paint_word(p+26u)!=0u?1.0-abs(1.0-fract(coverage*.5)*2.0):sat(coverage);}
 float alpha=clipped?0.0:color.a*coverage;frag_color=vec4(color.rgb*alpha,alpha);
}
#else
void main(){frag_color=vec4(1,0,1,1);}
#endif
