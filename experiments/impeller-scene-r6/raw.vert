#version 450 core
layout(location=0) in vec2 unit_pos;
layout(location=1) in vec4 quad_bounds;
layout(location=2) in vec4 quad_hsla;
uniform FrameInfo { vec4 viewport_offset; } frame_info;
out vec4 v_color;
vec4 hsla_to_rgba(vec4 hsla) {
 float h=hsla.x*6.0,s=hsla.y,l=hsla.z;
 float c=(1.0-abs(2.0*l-1.0))*s;
 float x=c*(1.0-abs(mod(h,2.0)-1.0));
 float m=l-c/2.0;
 vec3 col;
 if(h<1.0)col=vec3(c,x,0.0);
 else if(h<2.0)col=vec3(x,c,0.0);
 else if(h<3.0)col=vec3(0.0,c,x);
 else if(h<4.0)col=vec3(0.0,x,c);
 else if(h<5.0)col=vec3(x,0.0,c);
 else col=vec3(c,0.0,x);
 return vec4(col+vec3(m),hsla.w);
}
void main(){
 // Solid quads only; all remaining raw GPUI fields are left unchanged in the same buffer.
 vec2 delta=quad_bounds.x==0.0?vec2(0.0):frame_info.viewport_offset.zw;
 vec2 p=quad_bounds.xy+unit_pos*quad_bounds.zw+delta;
 gl_Position=vec4(p.x/abs(frame_info.viewport_offset.x)*2.0-1.0,1.0-p.y/frame_info.viewport_offset.y*2.0,0.0,1.0);
 v_color=(quad_bounds.x==0.0&&quad_bounds.y==0.0&&quad_bounds.z==4.0&&quad_bounds.w==4.0)?(frame_info.viewport_offset.x<0.0?vec4(18.0/255.0,211.0/255.0,79.0/255.0,1.0):vec4(1.0,0.0,1.0,1.0)):hsla_to_rgba(quad_hsla);
}

