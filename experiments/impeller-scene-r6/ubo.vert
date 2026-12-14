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
uniform FrameInfo { vec4 viewport_offset; } frame_info;
vec4 clip_pos(vec2 p){return vec4(p.x/abs(frame_info.viewport_offset.x)*2.0-1.0,1.0-p.y/frame_info.viewport_offset.y*2.0,0.0,1.0);}
#if defined(IMPELLER_TARGET_VULKAN)
layout(std140) uniform PaintData { vec4 words[1024]; } paint_data;
layout(std140) uniform PathOffsets { uvec4 bases; } path_offsets;
vec4 paint(uint n){return paint_data.words[n-path_offsets.bases.x];}
vec4 rgba(vec4 hsl){float h=hsl.x*6.0,c=(1.0-abs(2.0*hsl.z-1.0))*hsl.y,x=c*(1.0-abs(mod(h,2.0)-1.0)),m=hsl.z-c*.5;vec3 r;
if(h<1.0)r=vec3(c,x,0);else if(h<2.0)r=vec3(x,c,0);else if(h<3.0)r=vec3(0,c,x);else if(h<4.0)r=vec3(0,x,c);else if(h<5.0)r=vec3(x,0,c);else r=vec3(c,0,x);return vec4(r+vec3(m),hsl.w);}

void main(){
 uint p=tile_header.x*7u;
 vec4 mask=paint(p+1u);vec2 m0=mask.xy,m1=m0+mask.zw;
 vec2 lo=clamp(tile_bounds.xy,m0,m1),hi=clamp(tile_bounds.zw,lo,m1);
 vec4 c0=paint(p+2u),c1=paint(p+3u);
 v_header=tile_header;v_reference=tile_reference;v_box=tile_box;
 v_color=rgba(vec4(c0.zw,c1.xy));
 v_even_odd=floatBitsToUint(paint(p+6u).z);
 gl_Position=clip_pos(mix(lo,hi,unit_pos));
}
#else
void main(){v_header=tile_header;v_reference=tile_reference;v_box=tile_box;v_color=vec4(1,0,1,1);v_even_odd=0u;gl_Position=clip_pos(mix(tile_bounds.xy,tile_bounds.zw,unit_pos));}
#endif
