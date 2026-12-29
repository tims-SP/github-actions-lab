mod platform;
use platform::{api,checksum};
use wasmi::{Engine,Module,Linker,Store,Caller,Error};
use std::{time::Instant,hint::black_box};
const GUEST:&[u8]=include_bytes!("../guest.wasm");
const NS:&str="cavetto:native/probe@0.1.0";
fn median(mut s:Vec<f64>)->f64{s.sort_by(f64::total_cmp);s[s.len()/2]}
fn main(){
 let engine=Engine::default();let module=Module::new(&engine,GUEST).unwrap();let mut linker=Linker::<()>::new(&engine);
 linker.func_wrap(NS,"monotonic-ns", || api::clock() as i64).unwrap();
 linker.func_wrap(NS,"cpu-count", || api::cpus() as i32).unwrap();
 linker.func_wrap(NS,"platform-probe", || api::probe() as i32).unwrap();
 linker.func_wrap(NS,"checksum", |caller:Caller<'_,()>,p:i32,n:i32|->Result<i32,Error>{
   let n=usize::try_from(n).ok().filter(|n|*n<=1048576).ok_or_else(||Error::new("bad length"))?;
   let p=usize::try_from(p).map_err(|_|Error::new("bad offset"))?;let m=caller.get_export("memory").and_then(|e|e.into_memory()).ok_or_else(||Error::new("memory absent"))?;
   let end=p.checked_add(n).ok_or_else(||Error::new("range overflow"))?;let b=m.data(&caller).get(p..end).ok_or_else(||Error::new("range OOB"))?;
   Ok(checksum(b) as i32)
 }).unwrap();
 linker.func_wrap(NS,"platform-info", |mut caller:Caller<'_,()>,ret:i32|->Result<(),Error>{
   let v=api::info();let n=i32::try_from(v.len()).map_err(|_|Error::new("string size"))?;
   let r=caller.get_export("cabi_realloc").and_then(|e|e.into_func()).ok_or_else(||Error::new("realloc absent"))?.typed::<(i32,i32,i32,i32),i32>(&caller)?;
   let ptr=r.call(&mut caller,(0,0,1,n))?;let m=caller.get_export("memory").and_then(|e|e.into_memory()).ok_or_else(||Error::new("memory absent"))?;
   m.write(&mut caller,ptr as usize,v.as_bytes()).map_err(|_|Error::new("bad string write"))?;
   let mut b=[0u8;8];b[..4].copy_from_slice(&ptr.to_le_bytes());b[4..].copy_from_slice(&n.to_le_bytes());
   m.write(&mut caller,ret as usize,&b).map_err(|_|Error::new("bad ret area"))?;Ok(())
 }).unwrap();
 let mut store=Store::new(&engine,());let inst=linker.instantiate_and_start(&mut store,&module).unwrap();
 let v=inst.get_typed_func::<(),i32>(&store,"verify").unwrap();let verify=v.call(&mut store,()).unwrap();assert_eq!(verify,31);
 let f=inst.get_typed_func::<(i32,i32),i64>(&store,"bench").unwrap();let mut results=Vec::new();
 for k in 0..5{
   let n=if k==3{1000}else{50000};let mut a=vec![];let mut b=vec![];
   black_box(f.call(&mut store,(100,k)).unwrap());
   for _ in 0..7 {
     let t=Instant::now();let mut x=0u64;for _ in 0..n {let r=match k{0=>api::clock(),1=>api::cpus() as u64,2=>api::probe() as u64,3=>api::info().len() as u64,_=>checksum(black_box(&[2,4,6,8,10])) as u64};x=x.wrapping_add(black_box(r));}black_box(x);
     a.push(t.elapsed().as_secs_f64()*1e9/n as f64);
     let t=Instant::now();let y=f.call(&mut store,(n,k)).unwrap();black_box(y);if k==4{assert_eq!(y,(n*30) as i64);}
     b.push(t.elapsed().as_secs_f64()*1e9/n as f64);
   }
   results.push(serde_json::json!({"api":(["clock","cpu-count","platform-probe","platform-info","checksum"][k as usize]),"n":n,"native_ns":median(a.clone()),"wasmi_ns":median(b.clone()),"native_samples":a,"wasmi_samples":b}));
 }
 let report=serde_json::json!({"platform":std::env::consts::OS,"arch":std::env::consts::ARCH,"verify":verify,"cpu_count":api::cpus(),"info_len":api::info().len(),"runtime":"wasmi-2.0.6","results":results});
 #[cfg(target_os="ios")] {let d=std::path::PathBuf::from(std::env::var("HOME").unwrap()).join("Documents");std::fs::create_dir_all(&d).unwrap();std::fs::write(d.join("provider-result.json"),report.to_string()).unwrap();}
 println!("{report}");
}
