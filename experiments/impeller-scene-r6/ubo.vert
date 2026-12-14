#version 450
// R6.2: consume PathTile and PathPaint raw bytes. Paint preparation/clip
// belong in the vertex shader, as in GPUI WGPU, not per fragment.
layout(location=0) in vec2 unit_pos;
layout(location=1) in uvec4 tile_header;
layout(location=2) in vec4 tile_bounds;
layout(location=3) in vec2 tile_reference;
layout(location=4) in vec4 tile_box;
layout(location=0) flat out uvec4 v_header;
layout(location=1) flat out vec2 v_reference;
layout(location=2) flat out vec4 v_box;
layout(location=3) flat out vec4 v_color;
layout(location=4) flat out uint v_even_odd;
layout(location=5) flat out uint v_tag;
layout(location=6) flat out vec4 v_color1;
layout(location=7) flat out vec4 v_bounds;
layout(location=8) flat out vec4 v_fill_info;
uniform FrameInfo { vec4 viewport_offset; } frame_info;
vec4 clip_pos(vec2 p){return vec4(p.x/abs(frame_info.viewport_offset.x)*2.0-1.0,1.0-p.y/frame_info.viewport_offset.y*2.0,0.0,1.0);}
#if defined(IMPELLER_TARGET_VULKAN)
layout(std140) uniform PaintData { vec4 words[384]; } paint_data;
layout(std140) uniform PathOffsets { uvec4 bases; } path_offsets;
vec4 paint(uint n){return paint_data.words[n-path_offsets.bases.x];}
vec4 rgba(vec4 hsl){float h=hsl.x*6.0,c=(1.0-abs(2.0*hsl.z-1.0))*hsl.y,x=c*(1.0-abs(mod(h,2.0)-1.0)),m=hsl.z-c*.5;vec3 r;
if(h<1.0)r=vec3(c,x,0);else if(h<2.0)r=vec3(x,c,0);else if(h<3.0)r=vec3(0,c,x);else if(h<4.0)r=vec3(0,x,c);else if(h<5.0)r=vec3(x,0,c);else r=vec3(c,0,x);return vec4(r+vec3(m),hsl.w);}

vec3 linear_to_srgb(vec3 c){return mix(1.055*pow(max(c,vec3(0)),vec3(1./2.4))-.055,c*12.92,lessThan(c,vec3(.0031308)));}
vec3 srgb_to_linear(vec3 c){return mix(pow(max((c+.055)/1.055,vec3(0)),vec3(2.4)),c/12.92,lessThan(c,vec3(.04045)));}
vec4 linear_to_oklab(vec4 c){float l=dot(c.rgb,vec3(.4122214708,.5363325363,.0514459929)),m=dot(c.rgb,vec3(.2119034982,.6806995451,.1073969566)),s=dot(c.rgb,vec3(.0883024619,.2817188376,.6299787005));vec3 p=pow(max(vec3(l,m,s),vec3(0)),vec3(1./3.));return vec4(dot(p,vec3(.2104542553,.7936177850,-.0040720468)),dot(p,vec3(1.9779984951,-2.4285922050,.4505937099)),dot(p,vec3(.0259040371,.7827717662,-.8086757660)),c.a);}
vec4 oklab_to_linear(vec4 c){vec3 p=vec3(c.x+.3963377774*c.y+.2158037573*c.z,c.x-.1055613458*c.y-.0638541728*c.z,c.x-.0894841775*c.y-1.2914855480*c.z);p=p*p*p;return vec4(dot(p,vec3(4.0767416621,-3.3077115913,.2309699292)),dot(p,vec3(-1.2684380046,2.6097574011,-.3413193965)),dot(p,vec3(-.0041960863,-.7034186147,1.7076147010)),c.a);}

void main(){
 uint p=tile_header.x*7u;
 vec4 mask=paint(p+1u);vec2 m0=mask.xy,m1=m0+mask.zw;
 vec2 lo=clamp(tile_bounds.xy,m0,m1),hi=clamp(tile_bounds.zw,lo,m1);
 vec4 c0=paint(p+2u),c1=paint(p+3u);
 v_header=tile_header;v_reference=tile_reference;v_box=tile_box;
 v_tag=floatBitsToUint(c0.x);uint space=floatBitsToUint(c0.y);
 v_color=rgba(vec4(c0.zw,c1.xy));v_color1=vec4(0);v_bounds=paint(p);v_fill_info=vec4(c1.z,0,0,float(space));
 vec4 last=paint(p+6u);v_even_odd=floatBitsToUint(last.z);
 if(v_tag==1u){vec4 s0=paint(p+4u),s1=paint(p+5u);v_color=rgba(vec4(c1.w,s0.xyz));v_color1=rgba(s1);v_fill_info.yz=vec2(s0.w,last.x);
 if(space==0u){v_color.rgb=linear_to_srgb(v_color.rgb);v_color1.rgb=linear_to_srgb(v_color1.rgb);}else{v_color=linear_to_oklab(v_color);v_color1=linear_to_oklab(v_color1);}}
 
 gl_Position=clip_pos(mix(lo,hi,unit_pos));
}
#else
void main(){v_header=tile_header;v_reference=tile_reference;v_box=tile_box;v_color=vec4(1,0,1,1);v_even_odd=0u;v_tag=0u;v_color1=vec4(0);v_bounds=vec4(0);v_fill_info=vec4(0);gl_Position=clip_pos(mix(tile_bounds.xy,tile_bounds.zw,unit_pos));}
#endif

