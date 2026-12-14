// R6.1: mutate real, pinned GPUI Scene quad records, not a fabricated binary fixture.
use gpui::*;
use std::{ffi::{c_void,c_char,CStr},mem::{size_of,offset_of},io::Write,path::Path};
pub const STRIDE:usize=160;
const PALETTE:[u32;6]=[0xff0000,0x00ff00,0x0000ff,0xffff00,0xff00ff,0x00ffff];
fn rgb(c:u32)->Hsla{Rgba{r:((c>>16)&255)as f32/255.,g:((c>>8)&255)as f32/255.,b:(c&255)as f32/255.,a:1.}.into()}
fn packed(c:Hsla)->u32 {let c=Rgba::from(c);((c.r*255.).round()as u32)<<16|((c.g*255.).round()as u32)<<8|(c.b*255.).round()as u32}
fn quad(x:i32,y:i32,w:i32,h:i32,c:Hsla)->Quad{
 let bounds=Bounds{origin:point(ScaledPixels(x as f32),ScaledPixels(y as f32)),size:size(ScaledPixels(w as f32),ScaledPixels(h as f32))};
 Quad{order:0,border_style:BorderStyle::Solid,bounds,content_mask:ContentMask{bounds},background:c.into(),border_color:c,corner_radii:Corners::default(),border_widths:Edges::default()}
}
#[derive(Clone,Copy,Debug)]
#[repr(C)]
pub struct Span{pub first:u32,pub count:u32}
pub struct DynamicScene{
 pub scene:Scene,
 w:i32,h:i32,n:i32,profile:String,
 originals:Vec<Bounds<ScaledPixels>>,colors:Vec<usize>,body:Vec<usize>,marker:usize,
 pub dirty:Vec<Span>,pub builds:u64,pub structural:u64,pub updates:u64,pub logical_dirty_bytes:u64,
 last_tick:Option<u32>, base_count:i32,
}
impl DynamicScene{
 pub fn new(w:i32,h:i32,n:i32,profile:String)->Self{
  assert!(w>0&&h>0&&n>0);
  assert_eq!(size_of::<Quad>(),STRIDE);assert_eq!(offset_of!(Quad,bounds),8);assert_eq!(offset_of!(Quad,background),40);assert_eq!(size_of::<Background>(),72);
  let mut s=Self{scene:Scene::default(),w,h,n,profile,originals:vec![],colors:vec![],body:vec![],marker:0,dirty:vec![],builds:0,structural:0,updates:0,logical_dirty_bytes:0,last_tick:None,base_count:n};
  s.rebuild(n,false);s
 }
 fn rebuild(&mut self,n:i32,reverse:bool){
  self.n=n;
  let cols=((n*self.w)as f64/self.h as f64).sqrt().ceil() as i32;let rows=(n+cols-1)/cols;
  let mut scene=Scene::default();
  for k in 0..n{
   let i=if reverse{n-1-k}else{k};let x=9+(i%cols)*(self.w-18)/cols;let y=9+(i/cols)*(self.h-18)/rows;let x2=9+(i%cols+1)*(self.w-18)/cols;let y2=9+(i/cols+1)*(self.h-18)/rows;
   scene.insert_primitive(quad(x,y,x2-x-2,y2-y-2,rgb(PALETTE[(i%6)as usize])));
  }
  // Two opaque overlapping witnesses; reversing insertion changes the top pixel.
  let ordered=if reverse{[0x00ff00,0xff0000]}else{[0xff0000,0x00ff00]};
  for c in ordered{scene.insert_primitive(quad(2,self.h-8,5,5,rgb(c)));}
  scene.insert_primitive(quad(0,0,4,4,rgb(0xff00ff)));
  scene.finish();assert_eq!(scene.quads.len(),(n+3)as usize);
  self.originals=scene.quads.iter().map(|q|q.bounds).collect();
  self.colors=scene.quads.iter().map(|q|{let c=packed(q.background.as_solid().unwrap());PALETTE.iter().position(|&x|x==c).unwrap()}).collect();
  self.body=scene.quads.iter().enumerate().filter_map(|(i,q)|(q.bounds.origin.x.0>=9.).then_some(i)).collect();
  assert_eq!(self.body.len(),n as usize);
  self.marker=scene.quads.iter().position(|q|q.bounds.origin.x.0==0.).unwrap();
  self.scene=scene;self.builds+=1;
 }
 pub fn step(&mut self,tick:u32){
  assert_eq!(self.last_tick.map(|t|t+1).unwrap_or(0),tick);self.last_tick=Some(tick);
  self.dirty.clear();
  let structure=self.profile=="structural";
  let rebuild=if structure { match tick {
    40|120=>Some((self.base_count*2+3,tick==120)),
    80=>Some((self.base_count/2,false)),
    160=>Some((self.base_count,true)),
    _=>None
  }}else{None};
  if let Some((count,reverse))=rebuild{
    self.rebuild(count,reverse);self.structural+=1;
    self.dirty.push(Span{first:0,count:self.scene.quads.len()as u32});
  }else{
    let count=self.body.len();
    let pct=match self.profile.as_str(){"sparse1"=>1,"contig5"=>5,"scatter5"=>5,"contig25"=>25,"all100"=>100,"structural"=>5,_=>panic!("unknown mutation profile")};
    let take=(count*pct).div_ceil(100).max(1);
    let start=(tick as usize*37)%count;
    // For scattered changes, pick positions spread evenly around the entire array.
    let mut changed=Vec::with_capacity(take+1);
    for k in 0..take {
      let logical=if self.profile=="scatter5" {(start+k*count/take)%count}else{(start+k)%count};
      let i=self.body[logical];let c=(self.colors[i]+1)%PALETTE.len();self.colors[i]=c;
      let q=&mut self.scene.quads[i];let mut b=self.originals[i];
      let shift=(c%2)as f32;if b.size.width.0>2.0{b.origin.x.0+=shift;b.size.width.0-=shift;}
      q.bounds=b;q.content_mask.bounds=b;
      let col=rgb(PALETTE[c]);q.background=col.into();q.border_color=col;
      changed.push(i as u32);
    }
    self.updates+=take as u64;
    if tick==209 {let c=rgb(0x12d34f);let q=&mut self.scene.quads[self.marker];q.background=c.into();q.border_color=c;changed.push(self.marker as u32);}
    changed.sort_unstable();changed.dedup();
    for i in changed{if let Some(last)=self.dirty.last_mut(){if last.first+last.count==i{last.count+=1;continue;}}self.dirty.push(Span{first:i,count:1});}
  }
  self.logical_dirty_bytes+=self.dirty.iter().map(|r|r.count as u64*STRIDE as u64).sum::<u64>();
 }
 // Produce independent expected RGB pixels from authoritative CPU Scene *after* timing.
 pub fn expected(&self,path:&Path){
  let mut pixels=vec![0u8;(self.w*self.h*3)as usize];
  for q in &self.scene.quads{
   let c=packed(q.background.as_solid().unwrap());
   let x=q.bounds.origin.x.0.round()as i32;let y=q.bounds.origin.y.0.round()as i32;
   let x2=x+q.bounds.size.width.0.round()as i32;let y2=y+q.bounds.size.height.0.round()as i32;
   for py in y.max(0)..y2.min(self.h){for px in x.max(0)..x2.min(self.w){let i=((py*self.w+px)*3)as usize;pixels[i]=(c>>16)as u8;pixels[i+1]=(c>>8)as u8;pixels[i+2]=c as u8;}}
  }
  let mut f=std::fs::File::create(path).unwrap();f.write_all(&pixels).unwrap();
 }
}
#[unsafe(no_mangle)]
pub extern "C" fn cavetto_scene_build(w:i32,h:i32,n:i32)->*mut c_void{
 let p=std::env::var("DYNAMIC_PROFILE").unwrap();Box::into_raw(Box::new(DynamicScene::new(w,h,n,p))).cast()
}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn cavetto_scene_data(p:*const c_void)->*const u8{unsafe{(&*p.cast::<DynamicScene>()).scene.quads.as_ptr().cast()}}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn cavetto_scene_bytes(p:*const c_void)->usize{unsafe{(&*p.cast::<DynamicScene>()).scene.quads.len()*STRIDE}}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn cavetto_scene_free(p:*mut c_void){unsafe{drop(Box::from_raw(p.cast::<DynamicScene>()))}}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn cavetto_scene_step(p:*mut c_void,tick:u32){unsafe{(&mut*p.cast::<DynamicScene>()).step(tick)}}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn cavetto_scene_spans(p:*const c_void)->*const Span{unsafe{(&*p.cast::<DynamicScene>()).dirty.as_ptr()}}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn cavetto_scene_span_count(p:*const c_void)->usize{unsafe{(&*p.cast::<DynamicScene>()).dirty.len()}}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn cavetto_scene_meta(p:*const c_void,field:u32)->u64{let s=unsafe{&*p.cast::<DynamicScene>()};match field{0=>s.builds,1=>s.structural,2=>s.updates,3=>s.logical_dirty_bytes,_=>panic!("field")}}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn cavetto_scene_expected(p:*const c_void,path:*const c_char){let pth=unsafe{CStr::from_ptr(path)}.to_str().unwrap();unsafe{(&*p.cast::<DynamicScene>()).expected(Path::new(pth))}}
