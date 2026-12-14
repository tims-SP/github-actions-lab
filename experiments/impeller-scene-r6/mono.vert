#version 450
layout(location=0) in vec2 unit_pos;layout(location=1) in ivec4 tile_rect;layout(location=2) in vec4 glyph_bounds;layout(location=3) in vec4 clip_bounds;layout(location=4) in vec4 glyph_hsla;
layout(location=0) out vec2 uv;layout(location=1) flat out vec4 color;layout(location=2) out vec4 distances;
uniform FrameInfo { vec4 viewport_offset; } frame_info;
vec4 clip_pos(vec2 p){return vec4(p.x/abs(frame_info.viewport_offset.x)*2.0-1.0,1.0-p.y/frame_info.viewport_offset.y*2.0,0.0,1.0);}
vec4 rgba(vec4 hsl){float h=hsl.x*6.0,c=(1.0-abs(2.0*hsl.z-1.0))*hsl.y,x=c*(1.0-abs(mod(h,2.0)-1.0)),m=hsl.z-c*.5;vec3 r;
if(h<1.0)r=vec3(c,x,0);else if(h<2.0)r=vec3(x,c,0);else if(h<3.0)r=vec3(0,c,x);else if(h<4.0)r=vec3(0,x,c);else if(h<5.0)r=vec3(x,0,c);else r=vec3(c,0,x);return vec4(r+vec3(m),hsl.w);}
void main(){vec2 p=glyph_bounds.xy+unit_pos*glyph_bounds.zw;uv=(vec2(tile_rect.xy)+unit_pos*vec2(tile_rect.zw))/1024.0;color=rgba(glyph_hsla);distances=vec4(p-clip_bounds.xy,clip_bounds.xy+clip_bounds.zw-p);gl_Position=clip_pos(p);}