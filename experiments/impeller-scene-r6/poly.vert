#version 450
layout(location=0) in vec2 unit_pos;layout(location=1) in ivec4 tile_rect;layout(location=2) in float opacity;layout(location=3) in vec4 glyph_bounds;layout(location=4) in vec4 clip_bounds;
layout(location=0) out vec2 uv;layout(location=1) flat out float alpha;
uniform FrameInfo { vec4 viewport_offset; } frame_info;
vec4 clip_pos(vec2 p){return vec4(p.x/abs(frame_info.viewport_offset.x)*2.0-1.0,1.0-p.y/frame_info.viewport_offset.y*2.0,0.0,1.0);}
void main(){vec2 o=max(glyph_bounds.xy,clip_bounds.xy),e=min(glyph_bounds.xy+glyph_bounds.zw,clip_bounds.xy+clip_bounds.zw);vec2 p=o+unit_pos*max(e-o,vec2(0));uv=(vec2(tile_rect.xy)+(p-glyph_bounds.xy)/glyph_bounds.zw*vec2(tile_rect.zw))/1024.0;alpha=opacity;gl_Position=clip_pos(p);}