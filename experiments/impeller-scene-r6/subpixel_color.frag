#version 450
layout(location=0) in vec2 uv;
layout(location=1) flat in vec4 color;
layout(location=2) in vec4 distances;
layout(location=0) out vec4 frag_color;
uniform sampler2D glyph_atlas;
uniform GammaInfo {vec4 gamma_ratios;} gamma_info;
vec3 coverage(){
 vec3 a=texture(glyph_atlas,uv).rgb;
 float b=dot(color.rgb,vec3(.30,.59,.11)),k=.5*clamp(4.*(.75-b),0.,1.);
 a=a*(k+1.)/(a*k+1.);vec4 g=gamma_info.gamma_ratios;
 a=a+a*(1.-a)*((g.x*color.rgb+g.y)*a+g.z*color.rgb+g.w);
 if(any(lessThan(distances,vec4(0))))a=vec3(0);
 return a*color.a;
}
void main(){frag_color=vec4(color.rgb*coverage(),1);}
