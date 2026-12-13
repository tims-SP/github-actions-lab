#version 450 core
layout(location=0) in vec2 position;
layout(location=1) in vec4 color;
uniform FrameInfo { vec4 viewport_offset; } frame_info;
out vec4 v_color;
void main(){
 vec2 p=position+frame_info.viewport_offset.zw;
 gl_Position=vec4(p.x/frame_info.viewport_offset.x*2.0-1.0,1.0-p.y/frame_info.viewport_offset.y*2.0,0.0,1.0);
 v_color=color;
}