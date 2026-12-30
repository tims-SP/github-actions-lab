use std::{ffi::{CStr,CString,c_char},hint::black_box,sync::{Arc,atomic::{AtomicU32,Ordering}},thread::{ThreadId,JoinHandle},time::{Instant,Duration}};
use wasmtime::{Engine,Store,Result};
use wasmtime::component::{bindgen,Component,Linker,HasSelf,Resource,ResourceTable};
use libloading::Library;
@RESOURCE_STRUCTS@
pub struct Task { status:Arc<AtomicU32>,worker:Option<JoinHandle<()>> }
@NATIVE_RECORDS@
bindgen!({
    path:"../wit",world:"probe",
    with:{
@MAPPING@,
        "cavetto:generated/native.task": Task,
    },
    imports:{default:trappable},
});
use cavetto::generated::native::*;
struct Native {
@FIELDS@
}
impl Native {
    fn load(lib:&Library)->Result<Self>{Ok(Self{
@LOADS@
    })}
}
struct State {f:Native,table:ResourceTable,active:u32,owner:ThreadId}
impl State {
    fn guard(&self)->Result<()> {if std::thread::current().id()!=self.owner{Err(wasmtime::Error::msg("owner thread required"))}else{Ok(())}}
}
impl Host for State {
@HOST_IMPL@
    fn task_poll(&mut self,r:Resource<Task>)->Result<u32>{Ok(self.table.get(&r)?.status.load(Ordering::SeqCst))}
    fn task_cancel(&mut self,r:Resource<Task>)->Result<()> {let _=self.table.get(&r)?.status.compare_exchange(0,2,Ordering::SeqCst,Ordering::SeqCst);Ok(())}
}
@DROPS@
impl HostTask for State {
    fn drop(&mut self,r:Resource<Task>)->Result<()>{
        let mut t=self.table.delete(r)?;let _=t.status.compare_exchange(0,2,Ordering::SeqCst,Ordering::SeqCst);
        if let Some(worker)=t.worker.take(){worker.join().expect("native worker panic");}
        self.active-=1;Ok(())
    }
}
@DIRECT_TESTS@
fn median(a:&mut [f64])->f64{a.sort_by(f64::total_cmp);a[a.len()/2]}
fn main()->Result<()> {
    let args:Vec<_>=std::env::args().collect();
    let lib=unsafe {Library::new(std::fs::canonicalize(&args[1])?)?};
    let native=Native::load(&lib)?;
    let engine=Engine::default();let component=Component::from_file(&engine,&args[2])?;
    let mut linker=Linker::new(&engine);Probe::add_to_linker::<_,HasSelf<_>>(&mut linker,|s|s)?;
    let mut store=Store::new(&engine,State{f:native,table:ResourceTable::new(),active:0,owner:std::thread::current().id()});
    let p=Probe::instantiate(&mut store,&component,&linker)?;
    let count=p.call_verify(&mut store)?;assert!(count>0);assert_eq!(store.data().active,0);
    for expected in [1,2]{
        assert_eq!(p.call_task_start(&mut store)?,0);
        if expected==2{p.call_task_cancel(&mut store)?;}
        let mut status=0;
        for _ in 0..1000{status=p.call_task_poll(&mut store)?;if status>0{break}std::thread::sleep(Duration::from_millis(2));}
        assert_eq!(status,expected);p.call_task_drop(&mut store)?;assert_eq!(store.data().active,0);
    }
    println!("PASS_GENERATED_RUNTIME cases={count} resource_remaining=0 async_complete=1 async_cancel=2");
    for complex in [false,true] {
        let n=if complex{100_000}else{300_000};
        let mut ds=vec![];let mut ws=vec![];
        for r in 0..8{
            let instant=Instant::now();
            let direct=if complex{direct_complex(&store.data().f,n)}else{direct_scalar(&store.data().f,n)};
            let a=instant.elapsed().as_nanos() as f64/n as f64;
            let instant=Instant::now();
            let wasm=if complex{p.call_bench_complex(&mut store,n)?}else{p.call_bench(&mut store,n)?};
            let b=instant.elapsed().as_nanos() as f64/n as f64;
            assert!(direct!=0&&wasm!=0);if !complex {assert_eq!(direct,wasm);}
            assert_eq!(store.data().active,0);if r!=0{ds.push(a);ws.push(b)}
        }
        let a=median(&mut ds);let b=median(&mut ws);
        println!("PASS_GENERATED_BENCH complex={complex} direct_ns={a:.3} wasm_ns={b:.3} direct_samples={ds:?} wasm_samples={ws:?}");
    }
    let rejected=std::thread::spawn(move||Host::@GUARD@(store.data_mut()).is_err()).join().unwrap();
    assert!(rejected);println!("PASS_GENERATED_THREAD_GUARD wrong_thread_rejected=true");
    Ok(())
}
