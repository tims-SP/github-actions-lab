use gpui::*;
use std::{fs,io::Write,path::Path};
const PALETTE:[u32;6]=[0xff0000,0x00ff00,0x0000ff,0xffff00,0xff00ff,0x00ffff];
fn rgb(c:u32)->Hsla{Rgba{r:((c>>16)&255)as f32/255.,g:((c>>8)&255)as f32/255.,b:(c&255)as f32/255.,a:1.}.into()}
fn quad(x:i32,y:i32,w:i32,h:i32,c:Hsla)->Quad{
 let bounds=Bounds{origin:point(ScaledPixels(x as f32),ScaledPixels(y as f32)),size:size(ScaledPixels(w as f32),ScaledPixels(h as f32))};
 Quad{order:0,border_style:BorderStyle::Solid,bounds,content_mask:ContentMask{bounds},background:c.into(),border_color:c,corner_radii:Corners::default(),border_widths:Edges::default()}
}
fn main()->Result<()>{
 let arg=std::env::args().nth(1).unwrap();let dir=Path::new(&arg);fs::create_dir_all(dir)?;
 for (w,h) in [(800,480),(1280,720),(1920,1080)]{for n in [64,512,4096]{
  let cols=((n*w)as f64/h as f64).sqrt().ceil() as i32;let rows=(n+cols-1)/cols;
  let mut scene=Scene::default();
  for i in 0..n{let x=9+(i%cols)*(w-18)/cols;let y=9+(i/cols)*(h-18)/rows;let x2=9+(i%cols+1)*(w-18)/cols;let y2=9+(i/cols+1)*(h-18)/rows;scene.insert_primitive(quad(x,y,x2-x-2,y2-y-2,rgb(PALETTE[(i%6)as usize])));}
  scene.finish();assert_eq!(scene.quads.len(),n as usize);
  let path=dir.join(format!("quads-{w}-{h}-{n}.bin"));let mut f=fs::File::create(&path)?;
  for q in &scene.quads{let c=Rgba::from(q.background.as_solid().expect("solid"));for v in [q.bounds.origin.x.0,q.bounds.origin.y.0,q.bounds.size.width.0,q.bounds.size.height.0,c.r,c.g,c.b,c.a]{f.write_all(&v.to_le_bytes())?;}}
  println!("GPUI_EXPORT {w}x{h} n={n} scene.quads={} bytes={}",scene.quads.len(),n*32);
 }}
 Ok(())
}