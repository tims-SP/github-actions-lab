use cavetto_rune_host_renderer::harness::OffscreenSurface;
use cavetto_scene_mutation::{Scene,contract::HostEvent,ui_backend::{UiHostState,UiEventSink}};
use cavetto_motion::ClockMode;
use parking_lot::{Mutex,Condvar};
use serde_json::Value;
use sha2::{Sha256,Digest};
use std::{sync::{Arc,mpsc::Sender},time::Instant};
struct Sink;
impl UiEventSink for Sink {
 fn dispatch_events(&self,_:u64,_:Vec<HostEvent>,_:Option<Sender<Result<(),String>>>)->Result<(),String>{Ok(())}
}
fn main(){
 for path in std::env::args().skip(1){
  let input:Vec<Value>=serde_json::from_slice(&std::fs::read(&path).unwrap()).unwrap();
  if input.len()!=131 { eprintln!("SKIP_INCOMPLETE {} {}",path,input.len()); continue; }
  let mut scenes:[Scene;3]=std::array::from_fn(|_|Scene::default());
  let shared:Vec<_>=(0..3).map(|_|Arc::new((Mutex::new(UiHostState{generation:1,..Default::default()}),Condvar::new()))).collect();
  let mut surface:Vec<Option<OffscreenSurface>>=(0..3).map(|_|None).collect();
  let mut patch=[0.;3];let mut render=[0.;3];let mut frames=[0;3];let mut ops=[0;3];
  for item in &input{
   let a=item["app"].as_u64().unwrap() as usize;
   for batch in item["value"]["batches"].as_array().unwrap(){
    let t=Instant::now();let b=batch.as_array().unwrap();
    scenes[a].apply_batch(b).expect("actual Scene mutation");ops[a]+=b.len();
    shared[a].0.lock().scene=scenes[a].clone();
    patch[a]+=t.elapsed().as_secs_f64()*1000.;
    let t=Instant::now();
    if let Some(s)=surface[a].as_mut(){s.refresh();}
    else{let s=OffscreenSurface::new(shared[a].clone(),Arc::new(Sink),(1280.,900.));s.motion().lock().clock.set_mode(ClockMode::DeterministicTest);surface[a]=Some(s);}
    render[a]+=t.elapsed().as_secs_f64()*1000.;frames[a]+=1;
   }
  }
  for a in 0..3{
   let s=surface[a].as_mut().expect("app surface");
   let t=Instant::now();let rgba=s.rgba().expect("Rune CPU raster");
   assert!(rgba.len()>1000&&rgba.iter().any(|&p|p!=0));
   println!("RUNE_RESULT path={} app={} scene_ops={} frames={} scene_ms={:.3} frame_ms={:.3} capture_ms={:.3} pixels={} hash={:x}",path,a,ops[a],frames[a],patch[a],render[a],t.elapsed().as_secs_f64()*1000.,rgba.len()/4,Sha256::digest(&rgba));
  }
 }
}
