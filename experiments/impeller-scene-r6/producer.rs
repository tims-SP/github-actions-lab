//! R6.2/R6.3 authoritative GPUI producer. Use actual GPUI path binning,
//! CosmicTextSystem, AtlasState and repr(C) scene records.
use gpui::*;
use gpui_wgpu::CosmicTextSystem;
use std::{borrow::Cow,cell::RefCell,collections::HashMap,ffi::c_void,mem::{size_of,offset_of},rc::Rc};
pub const PAGE:i32=1024;
#[derive(Default,Clone,Debug)]
pub struct Counts{pub builds:u64,pub path_bins:u64,pub path_packs:u64,pub shapes:u64,pub raster_bounds:u64,pub glyph_rasters:u64,pub glyph_bytes:u64,pub atlas_hits:u64,pub path_cache_hits:u64,pub path_concat_bytes:u64,pub path_rebase_tiles:u64}
#[repr(C)]
#[derive(Clone,Copy)]
pub struct Upload{pub offset:u32,pub x:u32,pub y:u32,pub w:u32,pub h:u32,pub kind:u32,pub len:u32}
pub struct CpuBackend{alloc:[etagere::BucketedAtlasAllocator;2],pub bytes:Vec<u8>,pub uploads:Vec<Upload>}
impl CpuBackend{fn new()->Self{Self{alloc:[etagere::BucketedAtlasAllocator::new(etagere::size2(PAGE,PAGE)),etagere::BucketedAtlasAllocator::new(etagere::size2(PAGE,PAGE))],bytes:vec![],uploads:vec![]}}}
impl AtlasBackend for CpuBackend{
 fn insert(&mut self,kind:AtlasTextureKind,size:Size<DevicePixels>,data:&[u8])->gpui::Result<AtlasTile>{
  let idx=match kind{AtlasTextureKind::Monochrome=>0,AtlasTextureKind::Polychrome=>1,_=>panic!("subpixel is outside this fixture")};
  let allocation=self.alloc[idx].allocate(etagere::size2(size.width.0,size.height.0)).expect("fixture exceeds single atlas page");
  let x=allocation.rectangle.min.x;let y=allocation.rectangle.min.y;
  assert_eq!(data.len(),size.width.0 as usize*size.height.0 as usize*if idx==0{1}else{4});
  // Each row-tightly-packed glyph requires only 4-byte buffer offset alignment.
  self.bytes.resize(self.bytes.len().next_multiple_of(4),0);let off=self.bytes.len();
  self.bytes.extend_from_slice(data);
  self.uploads.push(Upload{offset:off as u32,x:x as u32,y:y as u32,w:size.width.0 as u32,h:size.height.0 as u32,kind:idx as u32,len:data.len()as u32});
  Ok(AtlasTile{texture_id:AtlasTextureId{index:0,kind},tile_id:allocation.id.into(),padding:0,bounds:Bounds{origin:point(DevicePixels(x),DevicePixels(y)),size}})
 }
 fn remove(&mut self,_tile:AtlasTile){panic!("fixture uses retained atlas keys")}
}
pub struct CpuAtlas(RefCell<AtlasState<CpuBackend>>);
impl CpuAtlas{
 pub fn new()->Self{Self(RefCell::new(AtlasState::new(CpuBackend::new())))}
 fn take(&self)->(Vec<u8>,Vec<Upload>){let mut s=self.0.borrow_mut();(std::mem::take(&mut s.backend.bytes),std::mem::take(&mut s.backend.uploads))}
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
struct LocalPacked{_keep:PaintedPath,paints:Vec<PathPaint>,curves:Vec<PathCurve>,tiles:Vec<PathTile>}
pub struct Fixture{
 pub scene:Scene,pub counters:Counts,
 w:i32,h:i32,n:i32,kind:String,profile:String,
 text:Option<CosmicTextSystem>,fonts:HashMap<String,FontId>,layouts:HashMap<(String,String,u32),Rc<LineLayout>>,bounds:HashMap<RenderGlyphParams,Bounds<DevicePixels>>,
 pub paints:Vec<PathPaint>,pub curves:Vec<PathCurve>,pub tiles:Vec<PathTile>,
 path_cache:Vec<Option<PaintedPath>>,pack_cache:HashMap<usize,LocalPacked>,
}
impl Fixture{
 pub fn new(w:i32,h:i32,n:i32,kind:String,profile:String)->Self{
  assert_eq!(size_of::<Quad>(),160);assert_eq!(size_of::<PathCurve>(),40);assert_eq!(size_of::<PathPaint>(),112);assert_eq!(size_of::<PathTile>(),56);
  assert_eq!(size_of::<MonochromeSprite>(),112);assert_eq!(offset_of!(MonochromeSprite,tile),8);assert_eq!(offset_of!(MonochromeSprite,bounds),40);assert_eq!(offset_of!(MonochromeSprite,transformation),88);assert_eq!(size_of::<PolychromeSprite>(),96);
  let text=if kind=="text"{Some(CosmicTextSystem::new("DejaVu Sans"))}else{None};
  Self{scene:Scene::default(),counters:Counts::default(),w,h,n,kind,profile,text,fonts:HashMap::new(),layouts:HashMap::new(),bounds:HashMap::new(),paints:vec![],curves:vec![],tiles:vec![],path_cache:vec![None;n as usize],pack_cache:HashMap::new()}
 }
 pub fn changed(&self)->bool{self.profile=="changed"}
 pub fn phase_at(&self,tick:usize)->Option<usize>{match self.profile.as_str(){"changed"=>match tick{0=>Some(0),105=>Some(1),_=>None},"continuous"|"sparse"|"scroll"|"zoom"=>Some(tick),_=>if tick==0{Some(0)}else{None}}}
 pub fn prepare(&mut self,phase:usize,atlas:Option<&dyn PlatformAtlas>,export:bool){
  self.scene=Scene::default();self.counters.builds+=1;
  let changing=matches!(self.profile.as_str(),"changed"|"continuous"|"sparse"|"scroll"|"zoom");
  self.scene.insert_primitive(marker(if changing{phase}else{1}));
  if self.kind=="path"{
   self.paths(phase);
   self.scene.finish();
   if export{
    self.paints.clear();self.curves.clear();self.tiles.clear();
    let mut active=std::collections::HashSet::new();
    for path in &self.scene.paths{
     let id=path.lab_tiles_identity();active.insert(id);
     let loc=match self.pack_cache.entry(id){std::collections::hash_map::Entry::Occupied(o)=>{self.counters.path_cache_hits+=1;o.into_mut()},std::collections::hash_map::Entry::Vacant(v)=>{let mut p=LocalPacked{_keep:path.clone(),paints:vec![],curves:vec![],tiles:vec![]};path.append_to(&mut p.paints,&mut p.curves,&mut p.tiles);self.counters.path_packs+=1;v.insert(p)}};
     let paint=self.paints.len()as u32;let curve=self.curves.len()as u32;self.paints.extend_from_slice(&loc.paints);self.curves.extend_from_slice(&loc.curves);
     self.tiles.extend(loc.tiles.iter().map(|t|PathTile{paint:paint+t.paint,curve_start:curve+t.curve_start,..*t}));
     self.counters.path_rebase_tiles+=loc.tiles.len()as u64;self.counters.path_concat_bytes+=(loc.paints.len()*size_of::<PathPaint>()+loc.curves.len()*size_of::<PathCurve>()+loc.tiles.len()*size_of::<PathTile>())as u64;
    }
    self.pack_cache.retain(|id,_|active.contains(id));
   }
  }else{
   self.text_scene(phase,atlas.expect("text atlas"));
   self.scene.finish();
  }
 }
 fn paths(&mut self,phase:usize){
  let cols=((self.n*self.w)as f64/self.h as f64).sqrt().ceil()as i32;
  let rows=(self.n+cols-1)/cols;
  let cellw=(self.w-18)as f32/cols as f32;let cellh=(self.h-18)as f32/rows as f32;
  for k in 0..self.n{
   let idx=k as usize;let dirty=self.path_cache[idx].is_none()||self.profile=="continuous"||self.profile=="changed"||(self.profile=="sparse"&&phase>0&&(phase-1)%self.n as usize==idx);
   if !dirty{self.scene.insert_primitive(self.path_cache[idx].as_ref().unwrap().clone());continue;}
   let x=9.+(k%cols)as f32*cellw;let y=9.+(k/cols)as f32*cellh;let w=cellw-4.;let h=cellh-4.;
   let p=|a:f32,b:f32|pt(x+a*w,y+b*h);
   let phase=if matches!(self.profile.as_str(),"continuous"|"sparse"){((phase*7+phase/self.n as usize)%16)as f32/15.}else{phase as f32};let bend=0.10+phase*0.16;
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
   let color=rgb([0xf03050,0x30e0a0,0x20a0ff,0xf0c020][(k%4)as usize]);let path=b.build().expect("GPUI path build");
   let path=PaintedPath::new(path,1.,clip,color.into());self.path_cache[idx]=Some(path.clone());self.scene.insert_primitive(path);self.counters.path_bins+=1;
  }
 }
 fn text_scene(&mut self,phase:usize,atlas:&dyn PlatformAtlas){
  let templates=[("DejaVu Serif","office ffi affine cafe\u{301}"),("Noto Sans CJK SC","中文字体 图形渲染 日本語"),("DejaVu Sans","مرحبا بالعالم العربية"),("DejaVu Serif","🚀 🦄 🧠 🫠")];
  let updated=("DejaVu Serif","Cavetto Qz Ω β naïve");
  let cols=((self.n*32+self.h-1)/self.h).max(1);
  let rows=(self.n+cols-1)/cols;let colw=self.w as f32/cols as f32;let lineh=(self.h-16)as f32/rows as f32;
  let scroll=self.profile=="scroll";let zoom=self.profile=="zoom";let font_size=px(if zoom{16.+(phase%5)as f32*4.}else{20.});
  for k in 0..self.n{
   let ix=(k%4)as usize;let (family,base)=if phase==1&&ix==0{updated}else{templates[ix]};let owned=if scroll{base.repeat(4)}else{base.to_owned()};let string=owned.as_str();
   let ts=self.text.as_ref().unwrap();
   let font_id=*self.fonts.entry(family.to_string()).or_insert_with(||ts.font_id(&font(family)).unwrap_or_else(|e|panic!("font {family}: {e}")));
   let key=(family.to_string(),string.to_string(),font_size.as_f32().to_bits());
   let layout=self.layouts.entry(key).or_insert_with(||{self.counters.shapes+=1;Rc::new(ts.layout_line(string,font_size,&[FontRun{len:string.len(),font_id}]))}).clone();
   let ox=(k%cols)as f32*colw+10.-if scroll{(phase%16)as f32*0.75}else{0.};let oy=8.+(k/cols)as f32*lineh+22.-if scroll{(phase%30)as f32*0.5}else{0.};
   let clip=ContentMask{bounds:Bounds{origin:pt(ox-1.,0.),size:size(px(colw-10.),px(self.h as f32))}}.scale(1.);
   for run in &layout.runs{for glyph in &run.glyphs{
    if glyph.id.0==0{panic!("missing glyph in {family}: {string}")}
    let gx=(ox+glyph.position.x.as_f32())*4.;let gy=oy+glyph.position.y.as_f32();
    let qx=if gx.fract()<=0.5{gx.floor()}else{gx.ceil()};let qx=qx/4.;let qy=if gy.fract()<=0.5{gy.floor()}else{gy.ceil()};
    let emoji=glyph.is_emoji;
    let params=RenderGlyphParams{font_id:run.font_id,glyph_id:glyph.id,font_size,subpixel_variant:point(if emoji{0}else{(qx.fract()*4.)as u8},0),scale_factor:1.,is_emoji:emoji,subpixel_rendering:false,dilation:0};
    let b=*self.bounds.entry(params.clone()).or_insert_with(||{self.counters.raster_bounds+=1;ts.glyph_raster_bounds(&params).expect("glyph raster bounds")});
    if b.size.width.0==0||b.size.height.0==0{continue;}
    let before=self.counters.glyph_rasters;
    let tile=atlas.get_or_insert_with(params.clone().into(),&mut||{let(size,bytes)=ts.rasterize_glyph(&params,b)?;self.counters.glyph_rasters+=1;self.counters.glyph_bytes+=bytes.len()as u64;Ok(Some((size,Cow::Owned(bytes))))}).expect("atlas").expect("tile");
    if self.counters.glyph_rasters==before{self.counters.atlas_hits+=1;}
    let bounds=Bounds{origin:point(ScaledPixels(qx.trunc()+b.origin.x.0 as f32),ScaledPixels(qy+b.origin.y.0 as f32)),size:tile.bounds.size.map(Into::into)};
    if emoji{self.scene.insert_primitive(PolychromeSprite{order:0,pad:0,tile,grayscale:false.into(),opacity:1.,bounds,content_mask:clip,corner_radii:Default::default()});}
    else{self.scene.insert_primitive(MonochromeSprite{order:0,animation:SpriteAnimationId::NONE,tile,bounds,content_mask:clip,color:rgb(0xffffff),transformation:TransformationMatrix::unit()});}
   }}
  }
 }
 pub fn counts(&self)->[u64;10]{let c=&self.counters;[c.builds,c.path_bins,c.path_packs,c.shapes,c.raster_bounds,c.glyph_rasters,c.glyph_bytes,c.atlas_hits,self.scene.monochrome_sprites.len()as u64,self.scene.polychrome_sprites.len()as u64]}
}
struct Producer{fixture:Fixture,atlas:CpuAtlas,upload_bytes:Vec<u8>,upload_meta:Vec<Upload>}
fn raw<T>(s:&[T])->(*const u8,usize){(s.as_ptr().cast(),std::mem::size_of_val(s))}
impl Producer{
 fn resource(&self,k:u32)->(*const u8,usize){match k{0=>raw(&self.fixture.scene.quads),1=>raw(&self.fixture.tiles),2=>raw(&self.fixture.curves),3=>raw(&self.fixture.paints),4=>raw(&self.fixture.scene.monochrome_sprites),5=>raw(&self.fixture.scene.polychrome_sprites),6=>raw(&self.upload_bytes),7=>raw(&self.upload_meta),_=>panic!("resource")}}
}
#[unsafe(no_mangle)]
pub extern "C" fn cavetto_scene_build(w:i32,h:i32,n:i32)->*mut c_void{
 let fixture=Fixture::new(w,h,n,std::env::var("RESOURCE_KIND").unwrap(),std::env::var("RESOURCE_PROFILE").unwrap());
 Box::into_raw(Box::new(Producer{fixture,atlas:CpuAtlas::new(),upload_bytes:vec![],upload_meta:vec![]})).cast()
}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn cavetto_scene_data(p:*const c_void)->*const u8{unsafe{(&*p.cast::<Producer>()).resource(0).0}}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn cavetto_scene_bytes(p:*const c_void)->usize{unsafe{(&*p.cast::<Producer>()).resource(0).1}}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn cavetto_scene_free(p:*mut c_void){unsafe{drop(Box::from_raw(p.cast::<Producer>()))}}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn cavetto_fixture_prepare(p:*mut c_void,phase:u32){let p=unsafe{&mut *p.cast::<Producer>()};p.fixture.prepare(phase as usize,Some(&p.atlas),true);(p.upload_bytes,p.upload_meta)=p.atlas.take();}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn cavetto_fixture_data(p:*const c_void,k:u32)->*const u8{unsafe{(&*p.cast::<Producer>()).resource(k).0}}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn cavetto_fixture_bytes(p:*const c_void,k:u32)->usize{unsafe{(&*p.cast::<Producer>()).resource(k).1}}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn cavetto_fixture_count(p:*const c_void,k:u32)->u64{unsafe{let p=&*p.cast::<Producer>();match k{0..=9=>p.fixture.counts()[k as usize],10=>p.fixture.counters.path_cache_hits,11=>p.fixture.counters.path_concat_bytes,12=>p.fixture.counters.path_rebase_tiles,_=>panic!("counter")}}}
#[unsafe(no_mangle)]
pub extern "C" fn cavetto_fixture_gamma(k:u32)->f32{get_gamma_correction_ratios(1.8)[k as usize]}

