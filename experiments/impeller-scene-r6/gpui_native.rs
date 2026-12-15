// Same real Scene producer and native GPUI WGPU surface renderer, not a headless renderer.
mod producer;
use gpui::*;
use gpui_wgpu::{GpuContext,WgpuRenderer,WgpuSurfaceConfig,wgpu};
use raw_window_handle::{HasDisplayHandle,HasWindowHandle,RawDisplayHandle,RawWindowHandle,DisplayHandle,WindowHandle,HandleError,XlibDisplayHandle,XlibWindowHandle};
use std::{ffi::{c_void,c_char,c_int,c_uint,c_ulong,CString},ptr::NonNull,rc::Rc,cell::RefCell,time::{Instant,Duration},io::Write,path::Path};
#[link(name="X11")]
unsafe extern "C" {
 fn XInitThreads()->c_int;
 fn XOpenDisplay(name:*const c_char)->*mut c_void;
 fn XDefaultScreen(d:*mut c_void)->c_int;
 fn XRootWindow(d:*mut c_void,s:c_int)->c_ulong;
 fn XCreateSimpleWindow(d:*mut c_void,parent:c_ulong,x:c_int,y:c_int,w:c_uint,h:c_uint,border:c_uint,fg:c_ulong,bg:c_ulong)->c_ulong;
 fn XStoreName(d:*mut c_void,w:c_ulong,s:*const c_char)->c_int;
 fn XMapWindow(d:*mut c_void,w:c_ulong)->c_int;
 fn XSync(d:*mut c_void,discard:c_int)->c_int;
 fn XDestroyWindow(d:*mut c_void,w:c_ulong)->c_int;
 fn XCloseDisplay(d:*mut c_void)->c_int;
}
#[derive(Debug,Clone)]
struct XWindow { display:usize,screen:i32,window:c_ulong }
impl HasDisplayHandle for XWindow {
 fn display_handle(&self)->std::result::Result<DisplayHandle<'_>,HandleError>{
  let h=XlibDisplayHandle::new(NonNull::new(self.display as *mut c_void),self.screen);Ok(unsafe{DisplayHandle::borrow_raw(RawDisplayHandle::Xlib(h))})
 }
}
impl HasWindowHandle for XWindow {
 fn window_handle(&self)->std::result::Result<WindowHandle<'_>,HandleError>{
  let h=XlibWindowHandle::new(self.window);Ok(unsafe{WindowHandle::borrow_raw(RawWindowHandle::Xlib(h))})
 }
}
fn rgb(c:u32)->Hsla{Rgba{r:((c>>16)&255)as f32/255.,g:((c>>8)&255)as f32/255.,b:(c&255)as f32/255.,a:1.}.into()}
fn rss(key:&str)->u64{
 let s=std::fs::read_to_string("/proc/self/status").unwrap();s.lines().find(|l|l.starts_with(key)).unwrap().split_whitespace().nth(1).unwrap().parse::<u64>().unwrap()*1024
}
fn main()->gpui::Result<()>{
 let n=std::env::var("DIRECT_COUNT")?.parse::<i32>()?;
 let w=std::env::var("DIRECT_WIDTH")?.parse::<i32>()?;
 let h=std::env::var("DIRECT_HEIGHT")?.parse::<i32>()?;
 let dir=std::path::PathBuf::from(std::env::var("DIRECT_OUT")?);
 let profile=std::env::var("RESOURCE_PROFILE")?;let kind=std::env::var("RESOURCE_KIND")?;
 let mut fixture=producer::Fixture::new(w,h,n,kind.clone(),profile.clone());
 let d=unsafe{XInitThreads();XOpenDisplay(std::ptr::null())};assert!(!d.is_null());
 let screen=unsafe{XDefaultScreen(d)};
 let win=unsafe{XCreateSimpleWindow(d,XRootWindow(d,screen),0,0,w as u32,h as u32,0,0,0)};assert!(win!=0);
 let name=CString::new("cavetto-direct-gpui-native").unwrap();
 unsafe{XStoreName(d,win,name.as_ptr());XMapWindow(d,win);XSync(d,0);}
 let window=XWindow{display:d as usize,screen,window:win};
 let context:GpuContext=Rc::new(RefCell::new(None));
 let mut renderer=WgpuRenderer::new(context.clone(),&window,WgpuSurfaceConfig{size:Size{width:DevicePixels(w),height:DevicePixels(h)},transparent:false,preferred_present_mode:Some(wgpu::PresentMode::Fifo)},None)?;
 if profile=="subpixel"{assert!(renderer.supports_dual_source_blending(),"native device does not support LCD dual-source");renderer.set_subpixel_layout(false);}
 let adapter=context.borrow().as_ref().unwrap().adapter.get_info();
 eprintln!("GPUI_NATIVE_ADAPTER {:?}",adapter);
 assert_eq!(adapter.backend,wgpu::Backend::Vulkan);
 let device=context.borrow().as_ref().unwrap().device.clone();
 let atlas=renderer.sprite_atlas().clone();let atlas_start=atlas.lab_atlas_bytes();let atlas_calls=atlas.lab_atlas_calls();let path_start=renderer.lab_path_packs();
 let start=Instant::now();let period=Duration::from_nanos(16_666_667);let mut next=start;
 let mut present_times=Vec::new();let mut update_times=Vec::new();let mut draw_times=Vec::new();let mut rss_samples=Vec::new();let mut per_upload=Vec::new();let mut per_records=Vec::new();
 let begin_upload=renderer.lab_native_upload();let begin_pass=renderer.lab_native_passes();
 let id=format!("{w}-{h}-{n}");
 let mid_capture=std::env::var("CAPTURE_MID").ok().as_deref()==Some("1");
 let mut failed=0;
 for tick in 0..210 {
  let now=Instant::now();if next>now{std::thread::sleep(next-now);}
  let begin=Instant::now();if let Some(phase)=fixture.phase_at(tick){fixture.prepare(phase,Some(atlas.as_ref()),false);}let updated=Instant::now();
  let previous=renderer.lab_native_upload();
  while !renderer.draw(&fixture.scene){failed+=1;assert!(failed<6,"native present repeatedly failed");std::thread::sleep(Duration::from_millis(2));}
  per_upload.push(renderer.lab_native_upload()-previous);per_records.push(fixture.scene.quads.len());
  let done=Instant::now();present_times.push(done.duration_since(start).as_nanos() as u64);
  update_times.push(updated.duration_since(begin).as_nanos() as u64);draw_times.push(done.duration_since(updated).as_nanos() as u64);
  if tick%15==0||tick==209{rss_samples.push(rss("VmRSS:"));}
  if mid_capture&&tick==105{
   device.poll(wgpu::PollType::Wait{submission_index:None,timeout:Some(Duration::from_secs(30))})?;
   std::fs::write(dir.join(format!("mid-{id}.json")),b"mid\n")?;
   let mt=Instant::now();while !dir.join(format!("ack-mid-{id}")).exists(){assert!(mt.elapsed()<Duration::from_secs(20));std::thread::sleep(Duration::from_millis(50));}
  }
  next=begin+period;
 }
 device.poll(wgpu::PollType::Wait{submission_index:None,timeout:Some(Duration::from_secs(30))})?;
 assert!(!renderer.device_lost());
 let upload=renderer.lab_native_upload()-begin_upload;let passes=renderer.lab_native_passes()-begin_pass;
 let mut csv=std::fs::File::create(dir.join(format!("present-{id}.csv")))?;
 writeln!(csv,"present_ns,scene_update_ns,draw_present_ns,records,upload_bytes")?;
 for i in 0..210{writeln!(csv,"{},{},{},{},{}",present_times[i],update_times[i],draw_times[i],per_records[i],per_upload[i])?;}csv.flush()?;
 let peak=rss("VmHWM:");
 let data=serde_json::json!({"mode":"gpui_native","profile":profile,"kind":kind,"w":w,"h":h,"n":n,"submits":210,"producer_counts":fixture.counts(),"subpixel_count":fixture.scene.subpixel_sprites.len(),"evicted_keys":fixture.evicted,"native_path_packs":renderer.lab_path_packs()-path_start,"native_atlas_gpu_upload_bytes":atlas.lab_atlas_bytes()-atlas_start,"native_atlas_gpu_upload_calls":atlas.lab_atlas_calls()-atlas_calls,"native_upload_bytes_total":upload,"native_upload_bytes_measured":per_upload[30..].iter().sum::<u64>(),"renderpasses":passes,"failed_draws":failed,"peak_rss":peak,"rss":rss_samples,"update_ns":update_times,"draw_present_ns":draw_times,"present_ns":present_times,"adapter":format!("{:?}",adapter),"explicit_frame_readback_bytes":0});
 std::fs::write(dir.join(format!("direct-{id}.json")),serde_json::to_string(&data)?)?;
 eprintln!("GPUI_NATIVE_READY presents=210 upload={upload} passes={passes} failed={failed}");
 let t=Instant::now();while !dir.join(format!("ack-{id}")).exists(){assert!(t.elapsed()<Duration::from_secs(20));std::thread::sleep(Duration::from_millis(50));}
 drop(atlas);drop(renderer);drop(device);drop(context);unsafe{XDestroyWindow(d,win);XCloseDisplay(d);}
 eprintln!("GPUI_NATIVE_CLEAN_SHUTDOWN");Ok(())
}

