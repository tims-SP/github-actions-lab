use gpui::*;
use gpui_wgpu::{WgpuHeadlessRenderer,CosmicTextSystem};
use std::{sync::Arc,fs,io::{Write,BufWriter},path::PathBuf,time::Instant,borrow::Cow};
const W:i32=128; const H:i32=128;
fn b(x:f32,y:f32,w:f32,h:f32)->Bounds<ScaledPixels>{Bounds{origin:point(ScaledPixels(x),ScaledPixels(y)),size:size(ScaledPixels(w),ScaledPixels(h))}}
fn color(r:u8,g:u8,b:u8)->Hsla{Rgba{r:r as f32/255.,g:g as f32/255.,b:b as f32/255.,a:1.}.into()}
fn quad(o:u32,x:f32,y:f32,w:f32,h:f32,c:Hsla)->Quad{let bounds=b(x,y,w,h);Quad{order:o,border_style:BorderStyle::Solid,bounds,content_mask:ContentMask{bounds},background:c.into(),border_color:c,corner_radii:Corners::default(),border_widths:Edges::default()}}
fn layer(child:Arc<Scene>,bounds:Bounds<ScaledPixels>)->CompositorLayer{CompositorLayer{order:2,bounds,transformed_bounds:bounds,content_mask:ContentMask{bounds:b(0.,0.,128.,128.)},corner_radii:Corners::default(),opacity:1.,transform:TransformationMatrix::unit(),content_blur_radius:ScaledPixels(0.),content_blur_algorithm:CompositorBlurAlgorithm::GaussianSeparable,backdrop_blur_radius:ScaledPixels(0.),backdrop_tint:transparent_black(),blend_mode:CompositorBlendMode::Normal,content:child}}
fn corners(v:f32)->Corners<ScaledPixels>{Corners{top_left:ScaledPixels(v),top_right:ScaledPixels(v),bottom_left:ScaledPixels(v),bottom_right:ScaledPixels(v)}}
fn rss()->u64{fs::read_to_string("/proc/self/status").unwrap_or_default().lines().find(|l|l.starts_with("VmRSS:")).and_then(|l|l.split_whitespace().nth(1)).and_then(|v|v.parse().ok()).unwrap_or(0)}
fn ms(t:Instant)->f64{t.elapsed().as_secs_f64()*1000.}
fn main()->Result<()>{
let dir=PathBuf::from(std::env::args().nth(1).unwrap());let mut r=WgpuHeadlessRenderer::new()?;println!("ADAPTER {}",r.lab_adapter());
let text=CosmicTextSystem::new_without_system_fonts("DejaVu Sans");text.add_fonts(vec![Cow::Owned(fs::read("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")?)])?;
let fid=text.font_id(&font("DejaVu Sans"))?;let line=text.layout_line("A",px(24.),&[FontRun{len:1,font_id:fid}]);
let params=RenderGlyphParams{font_id:line.runs[0].font_id,glyph_id:line.runs[0].glyphs[0].id,font_size:px(24.),subpixel_variant:point(0,0),scale_factor:1.,is_emoji:true,subpixel_rendering:false,dilation:0};
let atlas=r.sprite_atlas();let mask=fs::read(dir.join("mask.a8"))?;let rgba:Vec<u8>=mask.iter().flat_map(|&a|[255u8,255,255,a]).collect();let tile=atlas.get_or_insert_with(params.into(),&mut ||Ok(Some((size(DevicePixels(64),DevicePixels(64)),Cow::Owned(rgba.clone())))))?.unwrap();
let mut csv=BufWriter::new(fs::File::create(dir.join("native.csv"))?);writeln!(csv,"case,frame,record_ms,render_ms,readback_ms,rss_kib,targets_created,targets_reused,pool_bytes,blur_passes,backdrop_captures,scene_child_builds")?;
let mut images=BufWriter::new(fs::File::create(dir.join("native.rgba"))?);
let input=fs::read_to_string(dir.join("frames.csv"))?;let mut prev=String::new();let mut child=Arc::new(Scene::default());let mut static_scene:Option<Scene>=None;
for row in input.lines().skip(1){let v:Vec<_>=row.split(',').collect();let name=v[0];let f:u32=v[1].parse().unwrap();let angle:f32=v[2].parse().unwrap();let scale:f32=v[3].parse().unwrap();let tx:f32=v[4].parse().unwrap();let ty:f32=v[5].parse().unwrap();let opacity:f32=v[6].parse().unwrap();let t=Instant::now();let mut builds=0;
if prev!=name{
let mut c=Scene::default();
match name{
"opacity"|"clip"|"animation"=>{c.insert_primitive(quad(0,16.,16.,64.,64.,red()));c.insert_primitive(quad(1,32.,32.,64.,64.,blue()));},
"multiply"|"screen"=>{c.insert_primitive(quad(0,32.,32.,64.,64.,color(128,200,240)));},
"content_blur"=>{c.insert_primitive(quad(0,32.,32.,32.,48.,white()));},
_=>{}
}c.finish();child=Arc::new(c);static_scene=None;prev=name.to_owned();builds=1;
}
let scene=if name!="animation"&&static_scene.is_some(){static_scene.as_ref().unwrap()}else{
let mut s=Scene::default();
let mut l=layer(child.clone(),b(16.,16.,80.,80.));
match name{
"opacity"=>l.opacity=0.5,
"multiply"|"screen"=>{s.insert_primitive(quad(0,0.,0.,128.,128.,color(200,100,50)));l.bounds=b(32.,32.,64.,64.);l.transformed_bounds=l.bounds;l.blend_mode=if name=="multiply"{CompositorBlendMode::Multiply}else{CompositorBlendMode::Screen};},
"content_blur"=>{l.bounds=b(32.,32.,32.,48.);l.transformed_bounds=l.bounds;l.content_blur_radius=ScaledPixels(6.);s.insert_primitive(quad(3,96.,32.,16.,48.,white()));},
"backdrop_blur"=>{s.insert_primitive(quad(0,0.,0.,64.,128.,red()));s.insert_primitive(quad(1,64.,0.,64.,128.,blue()));l.bounds=b(40.,32.,48.,64.);l.transformed_bounds=l.bounds;l.backdrop_blur_radius=ScaledPixels(10.);},
"clip"=>{l.corner_radii=corners(20.);},
"mask"=>{s.insert_primitive(PolychromeSprite{order:0,pad:0,tile:tile.clone(),bounds:b(32.,32.,64.,64.),content_mask:ContentMask{bounds:b(0.,0.,128.,128.)},grayscale:false.into(),opacity:1.,corner_radii:Corners::default()});},
"animation"=>{l.opacity=opacity;l.corner_radii=corners(12.);l.transform=TransformationMatrix::unit().translate(point(ScaledPixels(tx),ScaledPixels(ty))).rotate(Radians(angle)).scale(size(scale,scale));let z=l.transform.transform_bounds_pixels(Bounds{origin:point(px(16.),px(16.)),size:size(px(80.),px(80.))});l.transformed_bounds=b(f32::from(z.origin.x),f32::from(z.origin.y),f32::from(z.size.width),f32::from(z.size.height));},
_=>panic!("unknown case")
}
if name!="mask"{s.insert_primitive(l);}s.finish();static_scene=Some(s);static_scene.as_ref().unwrap()
};let record=ms(t);let before=r.compositor_stats();
let t=Instant::now();r.render_scene(scene,size(DevicePixels(W),DevicePixels(H)))?;r.lab_wait()?;let render=ms(t);
let after=r.compositor_stats();let t=Instant::now();let image=r.lab_read_image()?;let read=ms(t);images.write_all(image.as_raw())?;
{writeln!(csv,"{name},{f},{record:.6},{render:.6},{read:.6},{},{},{},{},{},{},{builds}",rss(),after.targets_created-before.targets_created,after.targets_reused-before.targets_reused,after.active_pool_bytes,after.blur_passes_executed-before.blur_passes_executed,after.backdrop_captures_executed-before.backdrop_captures_executed)?;}
if f==47{println!("NATIVE {} pool={} captures={} passes={}",name,after.active_pool_bytes,after.backdrop_captures_executed,after.blur_passes_executed);}
}Ok(())
}
