use gpui::*;
use gpui_wgpu::{CosmicTextSystem,WgpuHeadlessRenderer};
use std::{fs,io::{Write,BufWriter},path::PathBuf,borrow::Cow,time::Instant};
use taffy::prelude as tf;
const W:i32=1024;const H:i32=768;const WARM:u32=12;const FRAMES:u32=60;const TOTAL:u32=WARM+FRAMES;
fn mask(w:f32,h:f32)->ContentMask<ScaledPixels>{ContentMask{bounds:Bounds{origin:point(ScaledPixels(0.),ScaledPixels(0.)),size:size(ScaledPixels(w),ScaledPixels(h))}}}
fn clip()->ContentMask<Pixels>{ContentMask{bounds:Bounds{origin:point(px(0.),px(0.)),size:size(px(W as f32),px(H as f32))}}}
fn path_at(x:i32,y:i32, small: bool)->Result<PaintedPath>{
 let mut p=PathBuilder::fill();let n=32;
 let at=|i:f32,r:f32|{let a=i*std::f32::consts::TAU/n as f32;point(px(x as f32+24.+r*a.cos()),px(y as f32+24.+r*a.sin()))};
 p.move_to(at(0.,20.));
 for i in 1..=n{let r=if i%2==0{20.}else{9.};p.curve_to(at(i as f32,r),at(i as f32-0.5,24.));}p.close();
 let c=if small{ContentMask{bounds:Bounds{origin:point(px(0.),px(0.)),size:size(px(48.),px(48.))}}}else{clip()};
 Ok(PaintedPath::new(p.build()?,1.,c,hsla(0.,0.,1.,1.).into()))
}
fn write_u32(f:&mut impl Write,v:u32)->std::io::Result<()>{f.write_all(&v.to_le_bytes())}
fn ms(t:Instant)->f64{t.elapsed().as_secs_f64()*1000.}
fn main()->Result<()>{
 let out=PathBuf::from(std::env::args().nth(1).unwrap());fs::create_dir_all(&out)?;
 let mut r=WgpuHeadlessRenderer::new()?;println!("NATIVE ADAPTER {}",r.lab_adapter());fs::write(out.join("adapter.txt"),r.lab_adapter())?;
 let text=CosmicTextSystem::new_without_system_fonts("DejaVu Sans");text.add_fonts(vec![Cow::Owned(fs::read("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")?)])?;
 let fid=text.font_id(&font("DejaVu Sans"))?;let line=text.layout_line("A",px(24.),&[FontRun{len:1,font_id:fid}]);
 let params=RenderGlyphParams{font_id:line.runs[0].font_id,glyph_id:line.runs[0].glyphs[0].id,font_size:px(24.),subpixel_variant:point(0,0),scale_factor:1.,is_emoji:false,subpixel_rendering:false,dilation:0};
 let bounds=text.glyph_raster_bounds(&params)?;let atlas=r.sprite_atlas();
 let mut raster_calls=0u64;let mut cache_calls=0u64;
 // First real atlas miss; capture the same bytes for consumer fixtures (one intentional evidence copy).
 let mut glyph_bytes=Vec::new();
 let tile=atlas.get_or_insert_with(params.clone().into(),&mut ||{raster_calls+=1;let(sz,b)=text.rasterize_glyph(&params,bounds)?;glyph_bytes.extend_from_slice(&b);Ok(Some((sz,Cow::Owned(b))))})?.unwrap();
 cache_calls+=1;let gw=tile.bounds.size.width.0;let gh=tile.bounds.size.height.0;assert_eq!(glyph_bytes.len(),(gw*gh)as usize);
 fs::write(out.join("glyph.a8"),&glyph_bytes)?;fs::write(out.join("glyph-size.txt"),format!("{gw} {gh}\n"))?;
 // Render complex path exactly once into a 48x48 headless target, export A8 coverage from white-on-black.
 let mut one=Scene::default();let pp=path_at(0,0,true)?;let tiles=pp.tile_count();one.insert_primitive(pp);one.finish();
 let t=Instant::now();let img=r.render_scene_to_image(&one,size(DevicePixels(48),DevicePixels(48)))?;let path_mask_ms=ms(t);
 let path_mask:Vec<u8>=img.pixels().map(|p|p.0[0]).collect();assert!(path_mask.iter().any(|&p|p>0));fs::write(out.join("path.a8"),&path_mask)?;
 println!("RESOURCE glyph={}x{} raster_calls={} path_tiles={} path_mask_ms={:.3} cold_counters={:?}",gw,gh,raster_calls,tiles,path_mask_ms,r.lab_counters());
 let workloads=[("glyph64",64,0),("glyph256",256,0),("glyph1024",1024,0),("path8",8,1),("path32",32,1),("transform1024",1024,2),("layout64",64,3),("layout256",256,3),("layout1024",1024,3)];
 let mut f=BufWriter::new(fs::File::create(out.join("frames.bin"))?);for v in [W as u32,H as u32,WARM,FRAMES,workloads.len() as u32]{write_u32(&mut f,v)?;}
 let mut csv=BufWriter::new(fs::File::create(out.join("native.csv"))?);writeln!(csv,"case,frame,layout_ms,scene_ms,render_wait_ms,atlas_staging_bytes,atlas_upload_bytes,atlas_upload_calls,buffer_upload_bytes,cache_requests,raster_calls,path_binnings")?;
 for (id,(name,n,mode)) in workloads.into_iter().enumerate(){
  for v in [id as u32,n as u32,mode]{write_u32(&mut f,v)?;}
  let mut tree:taffy::TaffyTree<()> = taffy::TaffyTree::new();let mut leaves=vec![];
  for _ in 0..n{leaves.push(tree.new_leaf(tf::Style{size:tf::Size{width:tf::length(24.),height:tf::length(20.)},flex_shrink:0.,..Default::default()})?);}
  let root=tree.new_with_children(tf::Style{display:tf::Display::Flex,flex_wrap:tf::FlexWrap::Wrap,size:tf::Size{width:tf::length(W as f32),height:tf::auto()},..Default::default()},&leaves)?;
  let mut static_paths=Vec::new();let mut path_binnings=0;
  if mode==1{for i in 0..n{static_paths.push(path_at((i%16)*60,(i/16)*60,false)?);path_binnings+=1;}}
  for frame in 0..TOTAL {
   let lt=Instant::now();let mut pos=Vec::with_capacity(n as usize);
   if mode==3 {let width=768.+(frame%48)as f32*5.;
    tree.set_style(root,tf::Style{display:tf::Display::Flex,flex_wrap:tf::FlexWrap::Wrap,size:tf::Size{width:tf::length(width),height:tf::auto()},..Default::default()})?;
    tree.compute_layout(root,tf::Size{width:tf::AvailableSpace::Definite(W as f32),height:tf::AvailableSpace::Definite(H as f32)})?;
    for leaf in &leaves{let l=tree.layout(*leaf)?;pos.push((l.location.x.round()as i32,l.location.y.round()as i32));}
   }else{for i in 0..n{pos.push(if mode==1{((i%16)*60,(i/16)*60)}else{((i%40)*24+if mode==2{(frame%4)as i32}else{0},(i/40)*26)});}}
   let lm=ms(lt);for &(x,y) in &pos{f.write_all(&x.to_le_bytes())?;f.write_all(&y.to_le_bytes())?;}
   let st=Instant::now();let before=r.lab_counters();let cache_before=cache_calls;let raster_before=raster_calls;
   let mut scene=Scene::default();
   if mode==1{for p in &static_paths{scene.insert_primitive(p.clone());}}
   else{for (x,y) in pos {cache_calls+=1;let tile=atlas.get_or_insert_with(params.clone().into(),&mut ||{raster_calls+=1;let(sz,b)=text.rasterize_glyph(&params,bounds)?;Ok(Some((sz,Cow::Owned(b))))})?.unwrap();
     scene.insert_primitive(MonochromeSprite{order:0,animation:SpriteAnimationId::NONE,tile,bounds:Bounds{origin:point(ScaledPixels(x as f32),ScaledPixels(y as f32)),size:size(ScaledPixels(gw as f32),ScaledPixels(gh as f32))},content_mask:mask(W as f32,H as f32),color:hsla(0.,0.,1.,1.),transformation:TransformationMatrix::unit()});}}
   scene.finish();let sm=ms(st);let rt=Instant::now();r.render_scene(&scene,size(DevicePixels(W),DevicePixels(H)))?;r.lab_wait()?;let rm=ms(rt);let after=r.lab_counters();
   if frame>=WARM{writeln!(csv,"{name},{frame},{lm:.6},{sm:.6},{rm:.6},{},{},{},{},{},{},{}",after[0]-before[0],after[1]-before[1],after[2]-before[2],after[3]-before[3],cache_calls-cache_before,raster_calls-raster_before,0)?;}
   if frame==TOTAL-1{let capture=r.render_scene_to_image(&scene,size(DevicePixels(W),DevicePixels(H)))?;fs::write(out.join(format!("native-{name}.rgba")),capture.as_raw())?;}
  }
  println!("NATIVE {name}: n={n}, layout_passes={}, path_binnings={path_binnings}, raster_calls_total={raster_calls}",if mode==3{TOTAL}else{0});
 }
 f.flush()?;csv.flush()?;assert_eq!(raster_calls,1);println!("NATIVE final cache_requests={cache_calls} raster_calls={raster_calls} counters={:?}",r.lab_counters());
 Ok(())
}
