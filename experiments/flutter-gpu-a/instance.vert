#version 450 core
layout(location=0) in vec2 unit_pos;
layout(location=1) in vec4 instance_rect;
layout(location=2) in vec4 instance_color;
uniform FrameInfo { vec4 viewport_offset; } frame_info;
out vec4 v_color;
void main(){
 vec2 p=instance_rect.xy+unit_pos*instance_rect.zw+frame_info.viewport_offset.zw;
 gl_Position=vec4(p.x/frame_info.viewport_offset.x*2.0-1.0,1.0-p.y/frame_info.viewport_offset.y*2.0,0.0,1.0);
 v_color=instance_color;
}