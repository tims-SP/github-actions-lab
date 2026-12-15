#version 450
// GPUI WGPU winding/coverage port; Slug algorithm Copyright 2017 Eric Lengyel, MIT.
layout(location=0) flat in uvec4 v_header;
layout(location=1) flat in vec2 v_reference;
layout(location=2) flat in vec4 v_box;
layout(location=3) flat in vec4 v_color;
layout(location=4) flat in uint v_even_odd;
layout(location=5) flat in uint v_tag;
layout(location=6) flat in vec4 v_color1;
layout(location=7) flat in vec4 v_bounds;
layout(location=8) flat in vec4 v_fill_info;

layout(location=0) out vec4 frag_color;
#if defined(IMPELLER_TARGET_VULKAN)
layout(std140) uniform CurveData { vec4 words[384]; } curve_data;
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

vec3 linear_to_srgb(vec3 c){return mix(1.055*pow(max(c,vec3(0)),vec3(1./2.4))-.055,c*12.92,lessThan(c,vec3(.0031308)));}
vec3 srgb_to_linear(vec3 c){return mix(pow(max((c+.055)/1.055,vec3(0)),vec3(2.4)),c/12.92,lessThan(c,vec3(.04045)));}
vec4 linear_to_oklab(vec4 c){float l=dot(c.rgb,vec3(.4122214708,.5363325363,.0514459929)),m=dot(c.rgb,vec3(.2119034982,.6806995451,.1073969566)),s=dot(c.rgb,vec3(.0883024619,.2817188376,.6299787005));vec3 p=pow(max(vec3(l,m,s),vec3(0)),vec3(1./3.));return vec4(dot(p,vec3(.2104542553,.7936177850,-.0040720468)),dot(p,vec3(1.9779984951,-2.4285922050,.4505937099)),dot(p,vec3(.0259040371,.7827717662,-.8086757660)),c.a);}
vec4 oklab_to_linear(vec4 c){vec3 p=vec3(c.x+.3963377774*c.y+.2158037573*c.z,c.x-.1055613458*c.y-.0638541728*c.z,c.x-.0894841775*c.y-1.2914855480*c.z);p=p*p*p;return vec4(dot(p,vec3(4.0767416621,-3.3077115913,.2309699292)),dot(p,vec3(-1.2684380046,2.6097574011,-.3413193965)),dot(p,vec3(-.0041960863,-.7034186147,1.7076147010)),c.a);}

float fmod(float a,float b){return a-b*trunc(a/b);}
float dither(vec2 p){uvec2 c=uvec2(p)&uvec2(3u);uint z=c.x^c.y;uint t=((z&1u)<<3u)|((c.y&1u)<<2u)|(z&2u)|((c.y&2u)>>1u);return (float(t)+.5)*.125-1.;}
vec4 background_color(vec2 position){
 vec4 color=v_color;
 if(v_tag==1u){
  float radians=(mod(v_fill_info.x,360.)-90.)*3.1415926/180.;
  vec2 direction=vec2(cos(radians),sin(radians)),sz=v_bounds.zw;
  if(sz.x>sz.y)direction.y*=sz.y/sz.x;else direction.x*=sz.x/sz.y;
  float extent=abs(direction.x)>abs(direction.y)?sz.x:sz.y;
  float dl=length(direction),span=v_fill_info.z-v_fill_info.y,offset=.5-v_fill_info.y;
  vec3 gradient=vec3(0);
  if(dl!=0.&&extent!=0.){if(span==0.)gradient=vec3(direction/(dl*extent)*1e30,offset*1e30);else gradient=vec3(direction/(dl*extent*span),offset/span);}
  float t=sat(dot(position-v_bounds.xy-sz*.5,gradient.xy)+gradient.z);
  color=mix(v_color,v_color1,t);if(v_fill_info.w==1.)color=oklab_to_linear(color);else color.rgb=srgb_to_linear(color.rgb);
  float dt=dither(position);color+=vec4(vec3(dt/255.),dt*1.5/255.);
 }else if(v_tag==2u){
  float e=v_fill_info.x,pw=(e/65535.)/255.,pi=mod(e,65535.)/255.,ph=pw+pi;
  float ang=3.1415926/4.,period=ph*sin(ang),threshold=period*(pw/ph)*.5;
  float pat=fmod(dot(position-v_bounds.xy,vec2(cos(ang),sin(ang))),period);
  color.a*=sat(.5-(min(pat,period-pat)-threshold));
 }else if(v_tag==3u){vec2 p=floor((position-v_bounds.xy)/v_fill_info.x);color.a*=sat(fmod(p.x+p.y,2.));}
 return color;
}

void main(){
 vec2 center=floor(gl_FragCoord.xy)+.5;
 float coverage=1.0;
 if(v_tag!=0u||(!any(lessThan(center,v_box.xy))&&!any(greaterThan(center,v_box.zw)))){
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
 vec4 color=background_color(gl_FragCoord.xy);float alpha=color.a*coverage;frag_color=vec4(color.rgb*alpha,alpha);
}
#else
void main(){frag_color=vec4(1,0,1,1);}
#endif

