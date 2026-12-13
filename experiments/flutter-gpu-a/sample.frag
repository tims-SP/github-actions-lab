#version 450 core
in vec2 v_uv;
uniform sampler2D source_texture;
out vec4 frag_color;
void main(){frag_color=texture(source_texture,v_uv);}