use std::{hint::black_box, time::{Instant,Duration}};
use wasmtime::{Engine, Store, Result};
use wasmtime::component::{bindgen, Component, Linker, HasSelf, Resource, ResourceTable};
use libloading::Library;

pub struct Source(u32);
pub struct Subscription(u32);
pub struct Task(u32);
bindgen!({
    path: "../guest/wit",
    world: "probe",
    with: {
        "cavetto:matrix/native.source": Source,
        "cavetto:matrix/native.subscription": Subscription,
        "cavetto:matrix/native.task": Task,
    },
    imports: { default: trappable },
});
use cavetto::matrix::native::{Host, HostSource, HostSubscription, HostTask, Snapshot};
type Dispatch = unsafe extern "C" fn(u32,u32)->u64;
struct State { table: ResourceTable, d: Dispatch }
impl State { fn op(&self, op:u32, id:u32)->u64 { unsafe{(self.d)(op,id)} } }
impl Host for State {
    fn open(&mut self)->Result<Resource<Source>> {let id=self.op(1,0) as u32;Ok(self.table.push(Source(id))?)}
    fn start(&mut self)->Result<Resource<Task>> {let id=self.op(8,0) as u32;Ok(self.table.push(Task(id))?)}
    fn active(&mut self)->Result<u32> {Ok(self.op(12,0) as u32)}
    fn owner_thread(&mut self)->Result<bool> {Ok(self.op(0,0)!=0)}
}
impl HostSource for State {
    fn value(&mut self,r:Resource<Source>)->Result<u64>{Ok(self.op(2,self.table.get(&r)?.0))}
    fn inspect(&mut self,r:Resource<Source>)->Result<Snapshot>{let id=self.table.get(&r)?.0;Ok(Snapshot{value:self.op(2,id),stamp:self.op(3,id),label:"cavetto".to_owned()})}
    fn subscribe(&mut self,r:Resource<Source>)->Result<Resource<Subscription>>{let id=self.op(4,self.table.get(&r)?.0) as u32;Ok(self.table.push(Subscription(id))?)}
    fn emit(&mut self,r:Resource<Source>)->Result<u32>{Ok(self.op(5,self.table.get(&r)?.0) as u32)}
    fn drop(&mut self,r:Resource<Source>)->Result<()>{let id=self.table.delete(r)?.0;self.op(7,id);Ok(())}
}
impl HostSubscription for State {
    fn count(&mut self,r:Resource<Subscription>)->Result<u32>{Ok(self.op(6,self.table.get(&r)?.0) as u32)}
    fn drop(&mut self,r:Resource<Subscription>)->Result<()>{let id=self.table.delete(r)?.0;self.op(7,id);Ok(())}
}
impl HostTask for State {
    fn poll(&mut self,r:Resource<Task>)->Result<u32>{Ok(self.op(9,self.table.get(&r)?.0) as u32)}
    fn trigger(&mut self,r:Resource<Task>)->Result<()>{self.op(10,self.table.get(&r)?.0);Ok(())}
    fn cancel(&mut self,r:Resource<Task>)->Result<()>{self.op(11,self.table.get(&r)?.0);Ok(())}
    fn drop(&mut self,r:Resource<Task>)->Result<()>{let id=self.table.delete(r)?.0;self.op(7,id);Ok(())}
}
fn median(v:&mut [f64])->f64{v.sort_by(f64::total_cmp);v[v.len()/2]}
fn main()->Result<()> {
 let args:Vec<_>=std::env::args().collect();
 let lib=unsafe{Library::new(std::fs::canonicalize(&args[1])?)?};
 let d:Dispatch=unsafe{*lib.get(b"cav_dispatch\0")?};
 let native=|op,id|unsafe{d(op,id)};
 assert_eq!(native(0,0),1);assert_eq!(std::thread::spawn(move||unsafe{d(0,0)}).join().unwrap(),0);
 let engine=Engine::default();let component=Component::from_file(&engine,"component.wasm")?;
 let mut linker=Linker::new(&engine);Probe::add_to_linker::<_,HasSelf<_>>(&mut linker,|s|s)?;
 let mut store=Store::new(&engine,State{table:ResourceTable::new(),d});
 let p=Probe::instantiate(&mut store,&component,&linker)?;
 let mask=p.call_verify_sync(&mut store)?;assert_eq!(mask,127);
 for expected in [1,2] {
  assert_eq!(p.call_begin_task(&mut store)?,0);
  if expected==1 {p.call_task_trigger(&mut store)?} else {p.call_task_cancel(&mut store)?}
  let mut status=0;
  for _ in 0..500 {status=p.call_task_poll(&mut store)?;if status!=0{break}std::thread::sleep(Duration::from_millis(2));}
  assert_eq!(status,expected);p.call_task_drop(&mut store)?;assert_eq!(native(12,0),0);
 }
 println!("PASS_RUST_COMPONENT mask={mask} worker_rejected=true complete=1 cancel=2 remaining=0");
 for record in [false,true] {
  let n=300_000;let mut direct=vec![];let mut component=vec![];
  for round in 0..8{
   let h=native(1,0) as u32;let t=Instant::now();let mut sum=0;
   for _ in 0..n{sum+=black_box(native(2,h));if record{black_box(native(3,h));black_box("cavetto");}}
   let a=t.elapsed().as_nanos() as f64/n as f64;native(7,h);
   let t=Instant::now();let v=if record{p.call_bench_record(&mut store,n)?}else{p.call_bench(&mut store,n)?};
   let b=t.elapsed().as_nanos() as f64/n as f64;assert_eq!(sum,v);assert_eq!(native(12,0),0);
   if round!=0{direct.push(a);component.push(b)}
  }
  let a=median(&mut direct);let b=median(&mut component);
  println!("PASS_RUST_BENCH record={record} native_ns={a:.3} component_ns={b:.3} native_samples={direct:?} wasm_samples={component:?}");
 }
 Ok(())
}
