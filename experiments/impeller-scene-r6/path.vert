#version 450
layout(location=0) in vec2 unit_pos;layout(location=1) in uvec4 tile_header;layout(location=2) in vec4 tile_bounds;layout(location=3) in vec2 tile_reference;layout(location=4) in vec4 tile_box;
layout(location=0) flat out uvec4 v_header;layout(location=1) flat out vec2 v_reference;layout(location=2) flat out vec4 v_box;
uniform FrameInfo { vec4 viewport_offset; } frame_info;
vec4 clip_pos(vec2 p){return vec4(p.x/abs(frame_info.viewport_offset.x)*2.0-1.0,1.0-p.y/frame_info.viewport_offset.y*2.0,0.0,1.0);}
void main(){v_header=tile_header;v_reference=tile_reference;v_box=tile_box;gl_Position=clip_pos(mix(tile_bounds.xy,tile_bounds.zw,unit_pos));}