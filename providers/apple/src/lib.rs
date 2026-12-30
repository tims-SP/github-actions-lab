use objc2::{MainThreadMarker,rc::Retained,runtime::{ProtocolObject,NSObjectProtocol}};
use objc2_foundation::{NSString,NSNotificationCenter,NSNotification,NSOperationQueue,NSProcessInfo};
use block2::RcBlock;
use std::{cell::RefCell,collections::HashMap,ptr::NonNull,sync::{Arc,Mutex,Condvar,atomic::{AtomicU32,Ordering}}};
struct Source{center:Retained<NSNotificationCenter>,label:Retained<NSString>}
struct Sub{source:u32,center:Retained<NSNotificationCenter>,observer:Retained<ProtocolObject<dyn NSObjectProtocol>>,count:Arc<AtomicU32>}
impl Drop for Sub{fn drop(&mut self){unsafe{self.center.removeObserver((*self.observer).as_ref())}}}
struct Task{queue:Retained<NSOperationQueue>,gate:Arc<(Mutex<u32>,Condvar)>,status:Arc<AtomicU32>}
impl Task{
 fn set(&self,v:u32){let (m,cv)=&*self.gate;let mut state=m.lock().unwrap();if *state==0{*state=v;cv.notify_one();}}
 fn new()->Self{let queue=NSOperationQueue::new();let gate=Arc::new((Mutex::new(0u32),Condvar::new()));let status=Arc::new(AtomicU32::new(0));let g=gate.clone();let s=status.clone();
 let b=RcBlock::new(move ||{let(m,c)=&*g;let mut v=m.lock().unwrap();while *v==0{v=c.wait(v).unwrap();}s.store(*v,Ordering::SeqCst);});
 unsafe{queue.addOperationWithBlock(&b)};Self{queue,gate,status}}
}
impl Drop for Task{fn drop(&mut self){self.set(2);self.queue.waitUntilAllOperationsAreFinished();}}
enum Entry{Source(Source),Sub(Sub),Task(Task)}
struct State{next:u32,slots:HashMap<u32,Entry>}
impl State{fn add(&mut self,e:Entry)->u64{let n=self.next;self.next+=1;self.slots.insert(n,e);n as u64}
 fn src(&self,a:u32)->&Source{match &self.slots[&a]{Entry::Source(s)=>s,_=>panic!("wrong source")}}
 fn task(&self,a:u32)->&Task{match &self.slots[&a]{Entry::Task(s)=>s,_=>panic!("wrong task")}}
 fn count(&self,a:u32)->u32{self.slots.values().map(|e|match e{Entry::Sub(s) if s.source==a=>s.count.load(Ordering::SeqCst),_=>0}).sum()}}
thread_local!{static STATE:RefCell<State>=RefCell::new(State{next:1,slots:HashMap::new()});}
#[no_mangle] pub extern "C" fn cav_dispatch(op:u32,a:u32)->u64{
 if op==0{return MainThreadMarker::new().is_some() as u64}
 assert!(MainThreadMarker::new().is_some());
 STATE.with(|cell|{let mut st=cell.borrow_mut();match op{
 1=>st.add(Entry::Source(Source{center:NSNotificationCenter::new(),label:NSString::from_str("cavetto")})),
 2=>st.src(a).label.length() as u64,
 3=>{let _=st.src(a);NSProcessInfo::processInfo().activeProcessorCount() as u64},
 4=>{let src=st.src(a);let center=src.center.clone();let count=Arc::new(AtomicU32::new(0));let c=count.clone();let b=RcBlock::new(move |_:NonNull<NSNotification>|{c.fetch_add(1,Ordering::SeqCst);});let observer=unsafe{center.addObserverForName_object_queue_usingBlock(Some(&src.label),None,None,&b)};st.add(Entry::Sub(Sub{source:a,center,observer,count}))},
 5=>{let before=st.count(a);let src=st.src(a);unsafe{src.center.postNotificationName_object(&src.label,None)};(st.count(a)-before) as u64},
 6=>match &st.slots[&a]{Entry::Sub(s)=>s.count.load(Ordering::SeqCst) as u64,_=>panic!("wrong sub")},
 7=>{drop(st.slots.remove(&a).unwrap());0},
 8=>st.add(Entry::Task(Task::new())),
 9=>st.task(a).status.load(Ordering::SeqCst) as u64,
 10=>{st.task(a).set(1);0},11=>{st.task(a).set(2);0},12=>st.slots.len() as u64,_=>panic!("unknown op")}})
}
