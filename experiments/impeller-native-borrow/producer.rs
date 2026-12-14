// Real pinned gpui::Scene, with the same raw #[repr(C)] Quad layout used by upstream WGPU.
use gpui::*;
use std::{mem::{size_of,offset_of},ffi::c_void};
const PALETTE:[u32;6]=[0xff0000,0x00ff00,0x0000ff,0xffff00,0xff00ff,0x00ffff];
fn rgb(c:u32)->Hsla{Rgba{r:((c>>16)&255)as f32/255.,g:((c>>8)&255)as f32/255.,b:(c&255)as f32/255.,a:1.}.into()}
fn quad(x:i32,y:i32,w:i32,h:i32,c:Hsla)->Quad{
 let bounds=Bounds{origin:point(ScaledPixels(x as f32),ScaledPixels(y as f32)),size:size(ScaledPixels(w as f32),ScaledPixels(h as f32))};
 Quad{order:0,border_style:BorderStyle::Solid,bounds,content_mask:ContentMask{bounds},background:c.into(),border_color:c,corner_radii:Corners::default(),border_widths:Edges::default()}
}
#[unsafe(no_mangle)]
pub extern "C" fn cavetto_scene_build(w:i32,h:i32,n:i32)->*mut c_void{
 assert!(w>0&&h>0&&n>0);
 assert_eq!(size_of::<Quad>(),160);assert_eq!(offset_of!(Quad,bounds),8);assert_eq!(offset_of!(Quad,background),40);assert_eq!(size_of::<Background>(),72);
 let cols=((n*w)as f64/h as f64).sqrt().ceil() as i32;let rows=(n+cols-1)/cols;
 let mut scene=Scene::default();
 for i in 0..n{let x=9+(i%cols)*(w-18)/cols;let y=9+(i/cols)*(h-18)/rows;let x2=9+(i%cols+1)*(w-18)/cols;let y2=9+(i/cols+1)*(h-18)/rows;scene.insert_primitive(quad(x,y,x2-x-2,y2-y-2,rgb(PALETTE[(i%6)as usize])));}
 // A diagnostic marker is included in the actual Scene and rendered by the same shader.
 scene.insert_primitive(quad(0,0,4,4,rgb(0x12d34f)));
 scene.finish();assert_eq!(scene.quads.len(),(n+1) as usize);
 eprintln!("GPUI_RAW_SCENE quads={} stride={} bounds_offset={} background_offset={} solid_color_offset=48 bytes={} builds=1",scene.quads.len(),size_of::<Quad>(),offset_of!(Quad,bounds),offset_of!(Quad,background),scene.quads.len()*size_of::<Quad>());
 Box::into_raw(Box::new(scene)).cast()
}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn cavetto_scene_data(scene:*const c_void)->*const u8{
 unsafe{(&*scene.cast::<Scene>()).quads.as_ptr().cast()}
}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn cavetto_scene_bytes(scene:*const c_void)->usize{
 unsafe{(&*scene.cast::<Scene>()).quads.len()*size_of::<Quad>()}
}
#[unsafe(no_mangle)]
pub unsafe extern "C" fn cavetto_scene_free(scene:*mut c_void){
 unsafe{drop(Box::from_raw(scene.cast::<Scene>()))};
}
