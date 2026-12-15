//! R6.2/R6.3 authoritative GPUI producer. Use actual GPUI path binning,
//! CosmicTextSystem, AtlasState and repr(C) scene records.
use gpui::*;
use gpui_wgpu::CosmicTextSystem;
use std::{borrow::Cow,cell::RefCell,collections::{HashMap,HashSet},ffi::c_void,mem::{size_of,offset_of},rc::Rc};
pub const PAGE:i32=1024;
#[derive(Default,Clone,Debug)]
pub struct Counts{pub builds:u64,pub path_bins:u64,pub path_packs:u64,pub shapes:u64,pub raster_bounds:u64,pub glyph_rasters:u64,pub glyph_bytes:u64,pub atlas_hits:u64,pub path_cache_hits:u64,pub path_concat_bytes:u64,pub path_rebase_tiles:u64}
#[repr(C)]
#[derive(Clone,Copy)]
pub struct Upload{pub offset:u32,pub x:u32,pub y:u32,pub w:u32,pub h:u32,pub kind:u32,pub page:u32,pub len:u32}
#[repr(C)]
#[derive(Clone,Copy)]
pub struct Batch{pub resource:u32,pub start:u32,pub count:u32,pub kind:u32,pub page:u32}
#[repr(C)]
#[derive(Clone,Copy)]
pub struct Retire{pub kind:u32,pub page:u32}
struct Page{alloc:etagere::BucketedAtlasAllocator,live:u32}
fn kind_index(k:AtlasTextureKind)->usize{match k{AtlasTextureKind::Monochrome=>0,AtlasTextureKind::Polychrome=>1,AtlasTextureKind::Subpixel=>2}}
pub struct CpuBackend{pages:[Vec<Option<Page>>;3],free:[Vec<usize>;3],pub bytes:Vec<u8>,pub uploads:Vec<Upload>,pub retired:Vec<Retire>,made:u64,freed:u64}
impl CpuBackend{fn new()->Self{Self{pages:std::array::from_fn(|_|vec![]),free:std::array::from_fn(|_|vec![]),bytes:vec![],uploads:vec![],retired:vec![],made:0,freed:0}}}
impl AtlasBackend for CpuBackend{
 fn insert(&mut self,kind:AtlasTextureKind,size:Size<DevicePixels>,data:&[u8])->gpui::Result<AtlasTile>{
  let idx=kind_index(kind);assert!(size.width.0<=PAGE&&size.height.0<=PAGE);
  let dimensions=etagere::size2(size.width.0,size.height.0);let mut allocated=None;
  for (i,p) in self.pages[idx].iter_mut().enumerate().rev(){if let Some(p)=p{if let Some(a)=p.alloc.allocate(dimensions){p.live+=1;allocated=Some((i,a));break;}}}
  let (page,allocation)=allocated.unwrap_or_else(||{
   let mut p=Page{alloc:etagere::BucketedAtlasAllocator::new(etagere::size2(PAGE,PAGE)),live:1};let a=p.alloc.allocate(dimensions).expect("glyph fits page");self.made+=1;
   let i=if let Some(i)=self.free[idx].pop(){self.pages[idx][i]=Some(p);i}else{self.pages[idx].push(Some(p));self.pages[idx].len()-1};(i,a)
  });
  let x=allocation.rectangle.min.x;let y=allocation.rectangle.min.y;
  assert_eq!(data.len(),size.width.0 as usize*size.height.0 as usize*if idx==0{1}else{4});
  self.bytes.resize(self.bytes.len().next_multiple_of(4),0);let off=self.bytes.len();self.bytes.extend_from_slice(data);
  self.uploads.push(Upload{offset:off as u32,x:x as u32,y:y as u32,w:size.width.0 as u32,h:size.height.0 as u32,kind:idx as u32,page:page as u32,len:data.len()as u32});
  Ok(AtlasTile{texture_id:AtlasTextureId{index:page as u32,kind},tile_id:allocation.id.into(),padding:0,bounds:Bounds{origin:point(DevicePixels(x),DevicePixels(y)),size}})
 }
 fn remove(&mut self,tile:AtlasTile){
  let kind=kind_index(tile.texture_id.kind);let i=tile.texture_id.index as usize;let p=self.pages[kind][i].as_mut().expect("page exists");p.alloc.deallocate(tile.tile_id.into());p.live-=1;
  if p.live==0{self.pages[kind][i]=None;self.free[kind].push(i);self.freed+=1;self.retired.push(Retire{kind:kind as u32,page:i as u32});}
 }
}
pub struct CpuAtlas(RefCell<AtlasState<CpuBackend>>);
impl CpuAtlas{
 pub fn new()->Self{Self(RefCell::new(AtlasState::new(CpuBackend::new())))}
 fn take(&self)->(Vec<u8>,Vec<Upload>,Vec<Retire>){let mut s=self.0.borrow_mut();(std::mem::take(&mut s.backend.bytes),std::mem::take(&mut s.backend.uploads),std::mem::take(&mut s.backend.retired))}
 fn counts(&self)->[u64;3]{let s=self.0.borrow();[s.backend.made,s.backend.freed,s.backend.made-s.backend.freed]}
}
impl PlatformAtlas for CpuAtlas{
 fn get_or_insert_with<'a>(&self,key:AtlasKey,build:&mut dyn FnMut()->gpui::Result<Option<(Size<DevicePixels>,Cow<'a,[u8]>)>>)->gpui::Result<Option<AtlasTile>>{self.0.borrow_mut().get_or_insert_with(key,build)}
 fn remove(&self,key:&AtlasKey){self.0.borrow_mut().remove(key)}
}
fn rgb(c:u32)->Hsla{Rgba{r:((c>>16)&255)as f32/255.,g:((c>>8)&255)as f32/255.,b:(c&255)as f32/255.,a:1.}.into()}
fn mask(w:i32,h:i32)->ContentMask<Pixels>{ContentMask{bounds:Bounds{origin:point(px(0.),px(0.)),size:size(px(w as f32),px(h as f32))}}}
fn marker(phase:usize)->Quad{
 let bounds=Bounds{origin:point(ScaledPixels(0.),ScaledPixels(0.)),size:size(ScaledPixels(4.),ScaledPixels(4.))};let c=rgb(if phase==0{0xff00ff}else{0x12d34f});
 Quad{order:0,border_style:BorderStyle::Solid,bounds,content_mask:ContentMask{bounds},background:c.into(),border_color:c,corner_radii:Corners::default(),border_widths:Edges::default()}
}
fn pt(x:f32,y:f32)->Point<Pixels>{point(px(x),px(y))}
#[repr(C)]
#[derive(Clone,Copy)]
pub struct PathSpan{pub first:u32,pub count:u32}
#[derive(Clone,Copy)]
struct PathSlot{id:usize,curve_start:usize,curve_capacity:usize,tile_start:usize,tile_capacity:usize,tile_count:usize}
struct LocalPacked{_keep:PaintedPath,paints:Vec<PathPaint>,curves:Vec<PathCurve>,tiles:Vec<PathTile>}
pub struct Fixture{
 pub scene:Scene,pub counters:Counts,
 w:i32,h:i32,n:i32,kind:String,profile:String,
 text:Option<CosmicTextSystem>,fonts:HashMap<String,FontId>,layouts:HashMap<(String,String,u32),Rc<LineLayout>>,bounds:HashMap<RenderGlyphParams,Bounds<DevicePixels>>,
 pub paints:Vec<PathPaint>,pub curves:Vec<PathCurve>,pub tiles:Vec<PathTile>,
 path_cache:Vec<Option<PaintedPath>>,pack_cache:HashMap<usize,LocalPacked>,path_slots:Vec<Option<PathSlot>>,pub path_spans:Vec<PathSpan>,atlas_keys:HashSet<AtlasKey>,pub batches:Vec<Batch>,pub evicted:u64,
}
impl Fixture{
 pub fn new(w:i32,h:i32,n:i32,kind:String,profile:String)->Self{
  assert_eq!(size_of::<Quad>(),160);assert_eq!(size_of::<PathCurve>(),40);assert_eq!(size_of::<PathPaint>(),112);assert_eq!(size_of::<PathTile>(),56);
  assert_eq!(size_of::<MonochromeSprite>(),112);assert_eq!(offset_of!(MonochromeSprite,tile),8);assert_eq!(offset_of!(MonochromeSprite,bounds),40);assert_eq!(offset_of!(MonochromeSprite,transformation),88);assert_eq!(size_of::<PolychromeSprite>(),96);
  let text=if kind=="text"{Some(CosmicTextSystem::new("DejaVu Sans"))}else{None};
  Self{scene:Scene::default(),counters:Counts::default(),w,h,n,kind,profile,text,fonts:HashMap::new(),layouts:HashMap::new(),bounds:HashMap::new(),paints:vec![],curves:vec![],tiles:vec![],path_cache:vec![None;n as usize],pack_cache:HashMap::new(),path_slots:vec![None;n as usize],path_spans:vec![],atlas_keys:HashSet::new(),batches:vec![],evicted:0}
 }
 pub fn changed(&self)->bool{self.profile=="changed"}
 pub fn phase_at(&self,tick:usize)->Option<usize>{match self.profile.as_str(){"changed"=>match tick{0=>Some(0),105=>Some(1),_=>None},"continuous"|"sparse"|"scroll"|"zoom"=>Some(tick),"evict"=>if tick%70==0{Some(tick/70)}else{None},_=>if tick==0{Some(0)}else{None}}}
 pub fn prepare(&mut self,phase:usize,atlas:Option<&dyn PlatformAtlas>,export:bool){
  self.scene=Scene::default();self.counters.builds+=1;
  let changing=matches!(self.profile.as_str(),"changed"|"continuous"|"sparse"|"scroll"|"zoom"|"evict");
  if self.kind=="text"&&matches!(self.profile.as_str(),"subpixel"|"text_color"){
   let bounds=Bounds{origin:point(ScaledPixels(0.),ScaledPixels(0.)),size:size(ScaledPixels(self.w as f32),ScaledPixels(self.h as f32))};let c=rgb(0x203044);self.scene.insert_primitive(Quad{order:0,border_style:BorderStyle::Solid,bounds,content_mask:ContentMask{bounds},background:c.into(),border_color:c,corner_radii:Corners::default(),border_widths:Edges::default()});
  }
  self.scene.insert_primitive(marker(if changing{phase}else{1}));
  if self.kind=="path"{
   self.paths(phase);
   self.scene.finish();
   if export{
    let sparse=self.profile=="sparse";
    if !sparse{self.paints.clear();self.curves.clear();self.tiles.clear();}
    self.path_spans.clear();let mut active=HashSet::new();
    let indices:HashMap<usize,usize>=if sparse{self.path_cache.iter().enumerate().filter_map(|(i,p)|p.as_ref().map(|p|(p.lab_tiles_identity(),i))).collect()}else{HashMap::new()};
    for path in &self.scene.paths{
     let id=path.lab_tiles_identity();active.insert(id);
     let loc=match self.pack_cache.entry(id){std::collections::hash_map::Entry::Occupied(o)=>{self.counters.path_cache_hits+=1;o.into_mut()},std::collections::hash_map::Entry::Vacant(v)=>{let mut p=LocalPacked{_keep:path.clone(),paints:vec![],curves:vec![],tiles:vec![]};path.append_to(&mut p.paints,&mut p.curves,&mut p.tiles);self.counters.path_packs+=1;v.insert(p)}};
     if sparse{
      let idx=indices[&id];let old=self.path_slots[idx];
      if old.is_none_or(|x|x.id!=id){
       // Stable per-path address ranges; old slack is never drawn or sampled.
       let cc=loc.curves.len().max(1).next_power_of_two();let tc=loc.tiles.len().max(1).next_power_of_two();
       let mut slot=old.unwrap_or(PathSlot{id:0,curve_start:0,curve_capacity:0,tile_start:0,tile_capacity:0,tile_count:0});
       if slot.curve_capacity<loc.curves.len().max(1){slot.curve_start=self.curves.len();slot.curve_capacity=cc;self.curves.resize(self.curves.len()+cc,PathCurve{p0:point(0.,0.),p1:point(0.,0.),a:point(0.,0.),b:point(0.,0.),sign:0.,pad:0});}
       if slot.tile_capacity<loc.tiles.len().max(1){slot.tile_start=self.tiles.len();slot.tile_capacity=tc;self.tiles.resize(self.tiles.len()+tc,PathTile{paint:0,curve_start:0,curve_count:0,backdrop:0,top_left:point(0.,0.),bottom_right:point(0.,0.),reference:point(0.,0.),curves_top_left:point(0.,0.),curves_bottom_right:point(0.,0.)});}
       if self.paints.len()!=self.n as usize{self.paints.resize(self.n as usize,loc.paints[0]);}
       self.paints[idx]=loc.paints[0];self.curves[slot.curve_start..slot.curve_start+loc.curves.len()].copy_from_slice(&loc.curves);
       for (i,t) in loc.tiles.iter().enumerate(){self.tiles[slot.tile_start+i]=PathTile{paint:idx as u32,curve_start:slot.curve_start as u32+t.curve_start,..*t};}
       slot.id=id;slot.tile_count=loc.tiles.len();self.path_slots[idx]=Some(slot);
       self.counters.path_rebase_tiles+=loc.tiles.len()as u64;self.counters.path_concat_bytes+=(loc.paints.len()*size_of::<PathPaint>()+loc.curves.len()*size_of::<PathCurve>()+loc.tiles.len()*size_of::<PathTile>())as u64;
      }
      let slot=self.path_slots[idx].unwrap();if slot.tile_count>0{self.path_spans.push(PathSpan{first:slot.tile_start as u32,count:slot.tile_count as u32});}
     }else{
      let paint=self.paints.len()as u32;let curve=self.curves.len()as u32;self.paints.extend_from_slice(&loc.paints);self.curves.extend_from_slice(&loc.curves);
      self.tiles.extend(loc.tiles.iter().map(|t|PathTile{paint:paint+t.paint,curve_start:curve+t.curve_start,..*t}));
      self.counters.path_rebase_tiles+=loc.tiles.len()as u64;self.counters.path_concat_bytes+=(loc.paints.len()*size_of::<PathPaint>()+loc.curves.len()*size_of::<PathCurve>()+loc.tiles.len()*size_of::<PathTile>())as u64;
     }
    }
    if !sparse&&!self.tiles.is_empty(){self.path_spans.push(PathSpan{first:0,count:self.tiles.len()as u32});}
    self.pack_cache.retain(|id,_|active.contains(id));
   }
  }else{
   let atlas=atlas.expect("text atlas");if self.profile=="evict"&&phase>0{for key in self.atlas_keys.drain(){atlas.remove(&key);self.evicted+=1;}}
   self.text_scene(phase,atlas);self.scene.finish();
   self.batches.clear();for b in self.scene.batches(){
    let (res,range,kind,page)=match b{PrimitiveBatch::Quads(r)=>(0,r,0,0),PrimitiveBatch::MonochromeSprites{texture_id,range}=>(4,range,0,texture_id.index),PrimitiveBatch::PolychromeSprites{texture_id,range}=>(5,range,1,texture_id.index),PrimitiveBatch::SubpixelSprites{texture_id,range}=>(7,range,2,texture_id.index),_=>panic!("unsupported text fixture batch")};
    if res==7{
     // Two-source emulation: only split and batch provably disjoint glyphs.
     // Preserve native order between groups; transformed glyphs conservatively use singletons.
     let mut start=range.start;let mut rects:Vec<Bounds<ScaledPixels>>=vec![];
     for i in range.clone(){let v=&self.scene.subpixel_sprites[i];let b=v.bounds.intersect(&v.content_mask.bounds);
      let transformed=v.transformation!=TransformationMatrix::unit();
      if transformed||rects.iter().any(|r|!r.intersect(&b).is_empty()){
       if i>start{self.batches.push(Batch{resource:res,start:start as u32,count:(i-start)as u32,kind,page});}start=i;rects.clear();
      }
      if transformed{self.batches.push(Batch{resource:res,start:i as u32,count:1,kind,page});start=i+1;}else{rects.push(b);}
     }
     if range.end>start{self.batches.push(Batch{resource:res,start:start as u32,count:(range.end-start)as u32,kind,page});}
    }else{self.batches.push(Batch{resource:res,start:range.start as u32,count:range.len()as u32,kind,page});}
   }
  }
 }
 fn paths(&mut self,phase:usize){
  let cols=((self.n*self.w)as f64/self.h as f64).sqrt().ceil()as i32;
  let rows=(self.n+cols-1)/cols;
  let cellw=(self.w-18)as f32/cols as f32;let cellh=(self.h-18)as f32/rows as f32;
  for k in 0..self.n{
   let idx=k as usize;let dirty=self.path_cache[idx].is_none()||self.profile=="continuous"||self.profile=="changed"||(self.profile=="sparse"&&phase>0&&(phase-1)%self.n as usize==idx);
   if !dirty{self.scene.insert_primitive(self.path_cache[idx].as_ref().unwrap().clone());continue;}
   let x=9.+(k%cols)as f32*cellw;let y=9.+(k/cols)as f32*cellh;let advanced=self.profile=="features";let w=if advanced{cellw*1.3}else{cellw-4.};let h=if advanced{cellh*1.22}else{cellh-4.};
   let p=|a:f32,b:f32|pt(x+a*w,y+b*h);
   let phase=if matches!(self.profile.as_str(),"continuous"|"sparse"){phase as f32/209.}else{phase as f32};let bend=0.10+phase*0.16;
   let mut b=if k%8==7{PathBuilder::stroke(px(2.5+phase)).dash_array(&[px(8.),px(4.)])}else if k%4==3{PathBuilder::stroke(px(2.5+phase))}else if k%4==1{PathBuilder::fill().with_style(PathStyle::Fill(FillOptions{fill_rule:FillRule::NonZero}))}else{PathBuilder::fill()};
   match k%4{
    0=>{ // Cubic/quad curves + even-odd hole.
     b.move_to(p(0.06,0.50));b.cubic_bezier_to(p(0.50,0.06),p(0.06,bend),p(0.23,0.02));b.cubic_bezier_to(p(0.94,0.50),p(0.77,0.02),p(0.94,bend));b.cubic_bezier_to(p(0.50,0.94),p(0.94,0.90),p(0.77,0.94));b.cubic_bezier_to(p(0.06,0.50),p(0.23,0.94),p(0.06,0.90));b.close();
     b.move_to(p(0.32,0.50));b.curve_to(p(0.50,0.30),p(0.32,0.30));b.curve_to(p(0.68,0.50),p(0.68,0.30));b.curve_to(p(0.50,0.70),p(0.68,0.70));b.curve_to(p(0.32,0.50),p(0.32,0.70));b.close();
    },
    1=>{ // Nonzero fill with cusps, intersecting contours.
     b.move_to(p(0.10,0.10));b.cubic_bezier_to(p(0.90,0.90),p(0.99,bend),p(0.05,1.-bend));b.line_to(p(0.10,0.90));b.cubic_bezier_to(p(0.90,0.10),p(0.05,0.1),p(0.95,0.8));b.close();
    },
    2=>{ // Dense polygon, deliberately winding in and out.
     for i in 0..20{let a=(i as f32)*std::f32::consts::PI/10.;let r=if i%2==0{0.46}else{0.22+phase*0.06};let p=p(0.5+r*a.cos(),0.5+r*a.sin());if i==0{b.move_to(p)}else{b.line_to(p)}}b.close();
    },
    _=>{ // Open cubic stroke and dashed secondary segment.
     b.move_to(p(0.05,0.18));b.cubic_bezier_to(p(0.95,0.78),p(0.25,0.95),p(0.75,bend));b.curve_to(p(0.80,0.90),p(0.98,0.95));
    }
   }
   let clip=if k%7==0{ContentMask{bounds:Bounds{origin:pt(x+w*0.15,y+h*0.12),size:size(px(w*0.72),px(h*0.76))}}}else{mask(self.w,self.h)};
   let clip=if self.profile=="features"&&k%3==0{ContentMask{bounds:clip.bounds.intersect(&Bounds{origin:pt(x+w*0.08,y+h*0.05),size:size(px(w*0.82),px(h*0.86))})}}else{clip};
   let color=rgb([0xf03050,0x30e0a0,0x20a0ff,0xf0c020][(k%4)as usize]);let path=b.build().expect("GPUI path build");
   let fill:Background=if advanced{match k%5{0=>linear_gradient(45.,linear_color_stop(color,0.12),linear_color_stop(rgb(0x3030f0),0.90)).opacity(0.85),1=>linear_gradient(145.,linear_color_stop(color,0.),linear_color_stop(rgb(0x9020d0),1.)).color_space(ColorSpace::Oklab).opacity(0.75),2=>pattern_slash(color,4.,5.).opacity(0.9),3=>checkerboard(color,8.).opacity(0.8),_=>color.opacity(0.55).into()}}else{color.into()};
   let path=PaintedPath::new(path,1.,clip,fill);self.path_cache[idx]=Some(path.clone());self.scene.insert_primitive(path);self.counters.path_bins+=1;
  }
 }
 fn text_scene(&mut self,phase:usize,atlas:&dyn PlatformAtlas){
  let templates=[("DejaVu Serif","office ffi affine cafe\u{301}"),("Noto Sans CJK SC","中文字体 图形渲染 日本語"),("DejaVu Sans","Cavetto 2026 مرحبا بالعالم 123-RTL (عربي)!"),("DejaVu Serif","🚀 🦄 🧠 🫠")];
  let updated=("Noto Sans CJK SC","Cavetto Qz Ω β مرحبا 🚀");
  let multi=self.profile=="multipage";let subpixel=self.profile=="subpixel";let cols=if multi{1}else{((self.n*32+self.h-1)/self.h).max(1)};
  let rows=(self.n+cols-1)/cols;let colw=self.w as f32/cols as f32;let lineh=(self.h-16)as f32/rows as f32;
  let scroll=self.profile=="scroll";let zoom=self.profile=="zoom";let font_size=px(if multi{44.}else if zoom{16.+(phase%5)as f32*4.}else{20.});
  for k in 0..self.n{
   let ix=(k%4)as usize;let (family,base)=if multi{("Noto Sans CJK SC","")}else if phase==1&&ix==0{updated}else{templates[ix]};let owned=if multi{(0..40).map(|i|char::from_u32(0x4e00+(k*40+i)as u32).unwrap()).collect::<String>()}else if scroll{base.repeat(4)}else{base.to_owned()};let string=owned.as_str();
   let ts=self.text.as_ref().unwrap();
   let font_id=*self.fonts.entry(family.to_string()).or_insert_with(||ts.font_id(&font(family)).unwrap_or_else(|e|panic!("font {family}: {e}")));
   let key=(family.to_string(),string.to_string(),font_size.as_f32().to_bits());
   let layout=self.layouts.entry(key).or_insert_with(||{
    self.counters.shapes+=1;
    let l=Rc::new(ts.layout_line(string,font_size,&[FontRun{len:string.len(),font_id}]));
    if !multi&&!scroll{
     let gcount:usize=l.runs.iter().map(|r|r.glyphs.len()).sum();
     if ix==0&&phase==0{assert!(gcount<string.chars().count(),"expected ligature/combining reduction: glyphs={gcount} chars={}",string.chars().count());}
     if ix==2{
      let glyphs:Vec<&ShapedGlyph>=l.runs.iter().flat_map(|r|r.glyphs.iter()).collect();
      assert!(glyphs.windows(2).any(|w|w[0].index>w[1].index),"expected bidi reordering in mixed LTR/RTL text, runs={} glyphs={}",l.runs.len(),glyphs.len());
     }
    }
    l
   }).clone();
   let ox=(k%cols)as f32*colw+10.-if scroll{(phase%16)as f32*0.75}else{0.};let oy=8.+(k/cols)as f32*lineh+if multi{40.}else{22.}-if scroll{(phase%30)as f32*0.5}else{0.};
   let clip=ContentMask{bounds:Bounds{origin:pt(ox-1.,0.),size:size(px(colw-10.),px(self.h as f32))}}.scale(1.);
   for run in &layout.runs{for glyph in &run.glyphs{
    if glyph.id.0==0{panic!("missing glyph in {family}: {string}")}
    let gx=(ox+glyph.position.x.as_f32())*4.;let gy=oy+glyph.position.y.as_f32();
    let qx=if gx.fract()<=0.5{gx.floor()}else{gx.ceil()};let qx=qx/4.;let qy=if gy.fract()<=0.5{gy.floor()}else{gy.ceil()};
    let emoji=glyph.is_emoji;
    let params=RenderGlyphParams{font_id:run.font_id,glyph_id:glyph.id,font_size,subpixel_variant:point(if emoji{0}else{(qx.fract()*4.)as u8},0),scale_factor:1.,is_emoji:emoji,subpixel_rendering:subpixel&&!emoji,dilation:0};
    let b=*self.bounds.entry(params.clone()).or_insert_with(||{self.counters.raster_bounds+=1;ts.glyph_raster_bounds(&params).expect("glyph raster bounds")});
    if b.size.width.0==0||b.size.height.0==0{continue;}
    let before=self.counters.glyph_rasters;
    let key:AtlasKey=params.clone().into();self.atlas_keys.insert(key.clone());let tile=atlas.get_or_insert_with(key,&mut||{let(size,bytes)=ts.rasterize_glyph(&params,b)?;self.counters.glyph_rasters+=1;self.counters.glyph_bytes+=bytes.len()as u64;Ok(Some((size,Cow::Owned(bytes))))}).expect("atlas").expect("tile");
    if self.counters.glyph_rasters==before{self.counters.atlas_hits+=1;}
    let bounds=Bounds{origin:point(ScaledPixels(qx.trunc()+b.origin.x.0 as f32),ScaledPixels(qy+b.origin.y.0 as f32)),size:tile.bounds.size.map(Into::into)};
    if emoji{self.scene.insert_primitive(PolychromeSprite{order:0,pad:0,tile,grayscale:false.into(),opacity:1.,bounds,content_mask:clip,corner_radii:Default::default()});}
    else{let color=if matches!(self.profile.as_str(),"subpixel"|"text_color"){rgb([0xffffff,0x72adea,0xeeee80,0x8899aa][ix])}else{rgb(0xffffff)};
     if subpixel{self.scene.insert_primitive(SubpixelSprite{order:0,pad:0,tile,bounds,content_mask:clip,color,transformation:TransformationMatrix::unit()});}
     else{self.scene.insert_primitive(MonochromeSprite{order:0,animation:SpriteAnimationId::NONE,tile,bounds,content_mask:clip,color,transformation:TransformationMatrix::unit()});}
    }
   }}
  }
 }
 pub fn counts(&self)->[u64;10]{let c=&self.counters;[c.builds,c.path_bins,c.path_packs,c.shapes,c.raster_bounds,c.glyph_rasters,c.glyph_bytes,c.atlas_hits,self.scene.monochrome_sprites.len()as u64,self.scene.polychrome_sprites.len()as u64]}
}
struct Producer{fixture:Fixture,atlas:CpuAtlas,upload_bytes:Vec<u8>,upload_meta:Vec<Upload>,retired:Vec<Retire>}
fn raw<T>(s:&[T])->(*const u8,usize){(s.as_ptr().cast(),std::mem::size_of_val(s))}
impl Producer{
 fn resource(&self,k:u32)->(*const u8,usize){match k{0=>raw(&self.fixture.scene.quads),1=>raw(&self.fixture.tiles),2=>raw(&self.fixture.curves),3=>raw(&self.fixture.paints),4=>raw(&self.fixture.scene.monochrome_sprites),5=>raw(&self.fixture.scene.polychrome_sprites),6=>raw(&self.upload_bytes),7=>raw(&self.fixture.scene.subpixel_sprites),8=>raw(&self.upload_meta),9=>raw(&self.fixture.batches),10=>raw(&self.retired),11=>raw(&self.fixture.path_spans),_=>panic!("resource")}}
}
#[unsafe(no_mangle)]
pub extern "C" fn cavetto_scene_build(w:i32,h:i32,n:i32)->*mut c_void{
 let fixture=Fixture::new(w,h,n,std::env::var("RESOURCE_KIND").unwrap(),std::env::var("RESOURCE_PROFILE").unwrap());
 Box::into_raw(Box::new(Producer{fixture,atlas:CpuAtlas::new(),upload_bytes:vec![],upload_meta:vec![],retired:vec![]})).cast()
}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn cavetto_scene_data(p:*const c_void)->*const u8{unsafe{(&*p.cast::<Producer>()).resource(0).0}}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn cavetto_scene_bytes(p:*const c_void)->usize{unsafe{(&*p.cast::<Producer>()).resource(0).1}}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn cavetto_scene_free(p:*mut c_void){unsafe{drop(Box::from_raw(p.cast::<Producer>()))}}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn cavetto_fixture_prepare(p:*mut c_void,phase:u32){let p=unsafe{&mut *p.cast::<Producer>()};p.fixture.prepare(phase as usize,Some(&p.atlas),true);(p.upload_bytes,p.upload_meta,p.retired)=p.atlas.take();}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn cavetto_fixture_data(p:*const c_void,k:u32)->*const u8{unsafe{(&*p.cast::<Producer>()).resource(k).0}}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn cavetto_fixture_bytes(p:*const c_void,k:u32)->usize{unsafe{(&*p.cast::<Producer>()).resource(k).1}}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn cavetto_fixture_count(p:*const c_void,k:u32)->u64{unsafe{let p=&*p.cast::<Producer>();match k{0..=9=>p.fixture.counts()[k as usize],10=>p.fixture.counters.path_cache_hits,11=>p.fixture.counters.path_concat_bytes,12=>p.fixture.counters.path_rebase_tiles,13=>p.fixture.scene.subpixel_sprites.len()as u64,14=>p.fixture.evicted,15..=17=>p.atlas.counts()[(k-15)as usize],_=>panic!("counter")}}}
#[unsafe(no_mangle)]
pub extern "C" fn cavetto_fixture_gamma(k:u32)->f32{get_gamma_correction_ratios(1.8)[k as usize]}

