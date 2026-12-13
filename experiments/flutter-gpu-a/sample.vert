#version 450 core
layout(location=0) in vec2 unit_pos;
out vec2 v_uv;
void main(){v_uv=unit_pos;gl_Position=vec4(unit_pos.x*2.0-1.0,1.0-unit_pos.y*2.0,0.0,1.0);}