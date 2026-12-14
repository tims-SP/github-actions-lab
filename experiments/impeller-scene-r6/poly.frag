#version 450
layout(location=0) in vec2 uv;layout(location=1) flat in float alpha;layout(location=0) out vec4 frag_color;uniform sampler2D glyph_atlas;
void main(){vec4 c=texture(glyph_atlas,uv);float a=c.a*alpha;frag_color=vec4(c.rgb*a,a);}