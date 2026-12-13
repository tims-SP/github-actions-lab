// Experiment-only Rust translation of the pinned GPUI WGPU path coverage algorithm.
// Reference: Zed 610ea4b8, crates/gpui_wgpu/src/shaders.wgsl (Apache-2.0).
// Coverage technique adapted by upstream from Eric Lengyel's SlugPixelShader (MIT).
use gpui::*;
use gpui_wgpu::WgpuHeadlessRenderer;
use serde_json::json;
use std::{fs,io::{Write,BufWriter},path::PathBuf,time::Instant};
const W:i32=128;const H:i32=128;const WARM:u32=8;const MEASURE:u32=40;const TOTAL:u32=WARM+MEASURE;
fn ms(t:Instant)->f64{t.elapsed().as_secs_f64()*1000.}
fn sat(v:f32)->f32{v.clamp(0.,1.)}
fn root(a:f32,b:f32,c:f32,direction:f32)->f32{let denom=b+direction*(b*b-4.*a*c).max(0.).sqrt();if denom==0.{0.}else{sat(-2.*c/denom)}}
fn correction(p:Point<f32>,step:f32,r:Point<f32>,cx:f32,cy:f32,w:&mut[f32;2]){
 if p.x<=r.x{w[0]-=step*((p.y<=cy)as u8 as f32-(p.y<=r.y)as u8 as f32);}
 if p.y<=r.y&&p.x<=cx{w[1]+=step;}
}
fn contribution(c:&PathCurve,cx:f32,cy:f32,w:&mut[f32;2],weight:&mut[f32;2]){
 let minx=c.p0.x.min(c.p1.x);let maxx=c.p0.x.max(c.p1.x);
 if c.p0.y<=cy&&cy<c.p1.y{
  if maxx<=cx-0.5{w[0]+=c.sign;}else{let t=root(c.a.y,c.b.y,c.p0.y-cy,1.);let x=(c.a.x*t+c.b.x)*t+c.p0.x;let distance=cx-x;w[0]+=c.sign*sat(distance+0.5);weight[0]=weight[0].max(sat(1.-2.*distance.abs()));}
 }
 if minx<=cx&&cx<maxx{
  let d=if c.p1.x>c.p0.x{1.}else{-1.};
  if c.p1.y<=cy-0.5{w[1]-=c.sign*d;}else if c.p0.y<cy+0.5{let t=root(c.a.x,c.b.x,c.p0.x-cx,d);let y=(c.a.y*t+c.b.y)*t+c.p0.y;let dist=cy-y;w[1]-=c.sign*d*sat(dist+0.5);weight[1]=weight[1].max(sat(1.-2.*dist.abs()));}
 }
}
fn coverage(tile:&PathTile,curves:&[PathCurve],x:f32,y:f32,even:bool)->f32{
 if x<tile.curves_top_left.x||y<tile.curves_top_left.y||x>tile.curves_bottom_right.x||y>tile.curves_bottom_right.y{return 1.;}
 let mut w=[tile.backdrop as f32;2];let mut weight=[0.;2];
 for c in &curves[tile.curve_start as usize..(tile.curve_start+tile.curve_count)as usize]{
  if c.p0.x.min(c.p1.x)>=x+0.5{break;}
  if c.p0.y<y+0.5{contribution(c,x,y,&mut w,&mut weight);correction(c.p0,c.sign,tile.reference,x,y,&mut w);correction(c.p1,-c.sign,tile.reference,x,y,&mut w);}
 }
 let v=((w[0]*weight[0]+w[1]*weight[1]).abs()/(weight[0]+weight[1]).max(1./65536.)).max(w[0].abs().min(w[1].abs()));
 if even{1.-(1.-(v*0.5).fract()*2.).abs()}else{sat(v)}
}
fn raster(paints:&[PathPaint],curves:&[PathCurve],tiles:&[PathTile])->Vec<u8>{
 let mut out=vec![0u8;(W*H)as usize];
 for tile in tiles{let paint=paints[tile.paint as usize];let c=paint.content_mask.bounds;
 let x0=((tile.top_left.x.max(c.origin.x.0)-0.5).ceil()as i32).clamp(0,W);
 let y0=((tile.top_left.y.max(c.origin.y.0)-0.5).ceil()as i32).clamp(0,H);
 let x1=((tile.bottom_right.x.min(c.origin.x.0+c.size.width.0)-0.5).ceil()as i32).clamp(0,W);
 let y1=((tile.bottom_right.y.min(c.origin.y.0+c.size.height.0)-0.5).ceil()as i32).clamp(0,H);
 for y in y0..y1{for x in x0..x1{let a=coverage(tile,curves,x as f32+0.5,y as f32+0.5,paint.even_odd.as_bool());
   let at=(y*W+x)as usize;let old=out[at]as f32/255.;out[at]=((a+old*(1.-a))*255.).round().clamp(0.,255.)as u8;
 }}
 }
 out
}
fn make_path(case:usize,frame:u32)->Result<PaintedPath>{
 let angle=frame as f32*0.11;let n=match case{0=>32,1=>64,2=>48,_=>32};
 let mut b=if case==2{PathBuilder::stroke(px(3.)).dash_array(&[px(7.),px(4.)])}else{PathBuilder::fill()};
 let at=|i:f32,r:f32|{let a=i*std::f32::consts::TAU/n as f32;point(px(64.+r*a.cos()),px(64.+r*a.sin()))};
 let rr=34.+6.*angle.sin();b.move_to(at(0.,rr));
 for k in 1..=n{let i=k as f32;let rad=if k%2==0{rr}else{rr*0.72+4.*(angle+i*0.4).sin()};
  if case==1{b.cubic_bezier_to(at(i,rad),at(i-0.7,rr+8.),at(i-0.25,rr-6.));}
  else{b.curve_to(at(i,rad),at(i-0.5,rr+10.));}
 }
 b.close();
 if case==3{let off=angle.sin()*7.;b.move_to(point(px(54.+off),px(46.)));b.line_to(point(px(80.+off),px(50.)));b.line_to(point(px(76.+off),px(77.)));b.line_to(point(px(47.+off),px(74.)));b.close();}
 let (x,y,w,h)=if case==3{(20.+(angle.sin()*10.),12.,95.,100.)}else{(0.,0.,W as f32,H as f32)};
 let clip=ContentMask{bounds:Bounds{origin:point(px(x),px(y)),size:size(px(w),px(h))}};
 Ok(PaintedPath::new(b.build()?,1.,clip,hsla(0.,0.,1.,1.).into()))
}
fn main()->Result<()>{
 let dir=PathBuf::from(std::env::args().nth(1).unwrap());fs::create_dir_all(&dir)?;
 let mut r=WgpuHeadlessRenderer::new()?;println!("ADAPTER {}",r.lab_adapter());
 let names=["quadratic32","cubic64","dashed48","holes_clip32"];
 let mut rows=BufWriter::new(fs::File::create(dir.join("path-frames.jsonl"))?);
 let mut csv=BufWriter::new(fs::File::create(dir.join("paths.csv"))?);writeln!(csv,"case,frame,prepare_ms,export_ms,cpu_raster_ms,native_render_ms,readback_ms,curves,tiles,export_typed_bytes,mask_bytes,cpu_max_error,cpu_mae,cpu_iou")?;
 let mut masks=BufWriter::new(fs::File::create(dir.join("cpu-masks.a8"))?);
 let mut refs=BufWriter::new(fs::File::create(dir.join("native-masks.a8"))?);
 for (case,name) in names.iter().enumerate(){
 let mut worst_iou=1f64;let mut worst_mae=0f64;
 for frame in 0..TOTAL{
  let t=Instant::now();let pp=make_path(case,frame)?;let prepare=ms(t);
  let t=Instant::now();let mut paints=vec![];let mut curves=vec![];let mut tiles=vec![];pp.append_to(&mut paints,&mut curves,&mut tiles);let export=ms(t);
  let t=Instant::now();let cpu=raster(&paints,&curves,&tiles);let cpu_ms=ms(t);
  let mut s=Scene::default();s.insert_primitive(pp);s.finish();
  let t=Instant::now();r.render_scene(&s,size(DevicePixels(W),DevicePixels(H)))?;r.lab_wait()?;let native_ms=ms(t);
  let t=Instant::now();let image=r.lab_read_image()?;let readback_ms=ms(t);
  let native:Vec<u8>=image.pixels().map(|p|p.0[0]).collect();let mut union=0;let mut inter=0;let mut sum=0u64;let mut max=0u8;
  for (&a,&b) in native.iter().zip(&cpu){if a>8||b>8{union+=1;}if a>8&&b>8{inter+=1;}let diff=a.abs_diff(b);max=max.max(diff);sum+=diff as u64;}
  let iou=inter as f64/union.max(1)as f64;let mae=sum as f64/(W*H)as f64;worst_iou=worst_iou.min(iou);worst_mae=worst_mae.max(mae);
  let paint=paints[0];let clip=paint.content_mask.bounds;
  let cdata:Vec<[f32;9]>=curves.iter().map(|c|[c.p0.x,c.p0.y,c.p1.x,c.p1.y,c.a.x,c.a.y,c.b.x,c.b.y,c.sign]).collect();
  let tdata:Vec<[f32;13]>=tiles.iter().map(|t|[t.curve_start as f32,t.curve_count as f32,t.backdrop as f32,t.top_left.x,t.top_left.y,t.bottom_right.x,t.bottom_right.y,t.reference.x,t.reference.y,t.curves_top_left.x,t.curves_top_left.y,t.curves_bottom_right.x,t.curves_bottom_right.y]).collect();
  writeln!(rows,"{}",json!({"case":name,"frame":frame,"measured":frame>=WARM,"w":W,"h":H,"clip":[clip.origin.x.0,clip.origin.y.0,clip.origin.x.0+clip.size.width.0,clip.origin.y.0+clip.size.height.0],"even":paint.even_odd.as_bool(),"curves":cdata,"tiles":tdata}))?;
  masks.write_all(&cpu)?;refs.write_all(&native)?;
  if frame>=WARM{let bytes=std::mem::size_of_val(&curves[..])+std::mem::size_of_val(&tiles[..])+std::mem::size_of_val(&paints[..]);writeln!(csv,"{name},{frame},{prepare:.6},{export:.6},{cpu_ms:.6},{native_ms:.6},{readback_ms:.6},{},{},{bytes},{},{max},{mae:.6},{iou:.6}",curves.len(),tiles.len(),cpu.len())?;}
 }
 println!("PATH_RESULT {name} worst_iou={worst_iou:.6} worst_mae={worst_mae:.6}");assert!(worst_iou>=0.97&&worst_mae<=2.5, "{name}: coverage diverged");
 }
 rows.flush()?;masks.flush()?;refs.flush()?;csv.flush()?;Ok(())
}
