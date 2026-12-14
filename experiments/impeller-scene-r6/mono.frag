#version 450
layout(location=0) in vec2 uv;layout(location=1) flat in vec4 color;layout(location=2) in vec4 distances;layout(location=0) out vec4 frag_color;
uniform sampler2D glyph_atlas;uniform GammaInfo {vec4 gamma_ratios;} gamma_info;
void main(){float a=texture(glyph_atlas,uv).r;float b=dot(color.rgb,vec3(.30,.59,.11));float k=clamp(4.0*(.75-b),0.0,1.0);a=a*(k+1.0)/(a*k+1.0);vec4 g=gamma_info.gamma_ratios;a=a+a*(1.0-a)*((g.x*b+g.y)*a+g.z*b+g.w);if(any(lessThan(distances,vec4(0))))a=0.0;a*=color.a;frag_color=vec4(color.rgb*a,a);}