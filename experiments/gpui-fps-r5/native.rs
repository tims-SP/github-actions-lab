use gpui::*;
use gpui_wgpu::WgpuHeadlessRenderer;
use std::time::Instant;
unsafe extern "C" {
 fn r5_begin(w:i32,h:i32,n:i32,fps:i32,slots:i32)->i32;
 fn r5_rects()->*const i32;
 fn r5_arm();
 fn r5_next()->i32;
 fn r5_present_rgba(p:*const u8,tick:i32);
 fn r5_row(record:f64,render:f64,read:f64,upload:u64,extra_copy:u64,records:i32);
 fn r5_end();
}
fn ms(t:Instant)->f64{t.elapsed().as_secs_f64()*1000.}
const PALETTE:[u32;6]=[0xff0000,0x00ff00,0x0000ff,0xffff00,0xff00ff,0x00ffff];
fn rgb(c:u32)->Hsla{Rgba{r:((c>>16)&255)as f32/255.,g:((c>>8)&255)as f32/255.,b:(c&255)as f32/255.,a:1.}.into()}
fn quad(x:i32,y:i32,w:i32,h:i32,c:Hsla)->Quad{
 let bounds=Bounds{origin:point(ScaledPixels(x as f32),ScaledPixels(y as f32)),size:size(ScaledPixels(w as f32),ScaledPixels(h as f32))};
 Quad{order:0,border_style:BorderStyle::Solid,bounds,content_mask:ContentMask{bounds},background:c.into(),border_color:c,corner_radii:Corners::default(),border_widths:Edges::default()}
}
fn main()->Result<()>{
 let mut r=WgpuHeadlessRenderer::new()?;println!("R5 GPUI {:?}",r.lab_adapter());
 let colors=PALETTE.map(rgb);
 for (w,h) in [(800,480),(1280,720),(1920,1080)]{for n in [64,512,4096]{for fps in [0,60,120,144]{
  unsafe{assert_eq!(r5_begin(w,h,n,fps,if fps==0{120}else{144}),0);}
  let rects=unsafe{std::slice::from_raw_parts(r5_rects(),n as usize*5)};
  let mut frame=|tick:i32,measured:bool|->Result<()>{
   let t=Instant::now();let mut scene=Scene::default();let dx=tick%9-4;let dy=tick%7-3;
   for x in rects.chunks_exact(5){scene.insert_primitive(quad(x[0]+dx,x[1]+dy,x[2],x[3],colors[x[4]as usize]));}
   scene.insert_primitive(quad(0,0,4,4,colors[(tick%6)as usize]));scene.finish();
   let record=ms(t);let before=r.lab_upload_bytes();let t=Instant::now();r.render_scene(&scene,size(DevicePixels(w),DevicePixels(h)))?;r.lab_wait()?;let render=ms(t);let upload=r.lab_upload_bytes()-before;
   let t=Instant::now();let img=r.lab_read_image()?;let read=ms(t);
   unsafe{r5_present_rgba(img.as_raw().as_ptr(),tick);if measured{r5_row(record,render,read,upload,0,1)}};Ok(())
  };
  for tick in 0..8{frame(tick,false)?;}unsafe{r5_arm();}
  loop{let tick=unsafe{r5_next()};if tick<0{break;}frame(tick,true)?;}
  drop(frame);unsafe{r5_end();}
 }}}
 Ok(())
}