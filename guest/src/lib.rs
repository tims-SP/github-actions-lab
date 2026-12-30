wit_bindgen::generate!({path:"wit",world:"probe"});
use cavetto::matrix::native;
use std::cell::RefCell;
thread_local!{static TASK:RefCell<Option<native::Task>>=const{RefCell::new(None)};}
struct Component;
impl Guest for Component {
    fn verify_sync()->u32 {
        let mut mask=0;
        if native::owner_thread() && native::active()==0 {mask|=1;}
        let src=native::open();
        if native::active()==1 && src.value()>0 {mask|=2;}
        let r=src.inspect();
        if r.value==src.value() && r.stamp>0 && r.label=="cavetto" {mask|=4;}
        let s=src.subscribe();
        if s.count()==0 && src.emit()==1 && s.count()==1 {mask|=8;}
        drop(s);
        if native::active()==1 && src.emit()==0 {mask|=16;}
        let s2=src.subscribe();
        drop(src);
        if s2.count()==0 && native::active()==1 {mask|=32;}
        drop(s2);
        if native::active()==0 {mask|=64;}
        mask
    }
    fn begin_task()->u32 {TASK.with(|cell| {let t=native::start();let p=t.poll();let mut c=cell.borrow_mut();assert!(c.is_none());*c=Some(t);p})}
    fn task_trigger(){TASK.with(|c|c.borrow().as_ref().unwrap().trigger())}
    fn task_cancel(){TASK.with(|c|c.borrow().as_ref().unwrap().cancel())}
    fn task_poll()->u32 {TASK.with(|c|c.borrow().as_ref().unwrap().poll())}
    fn task_drop(){TASK.with(|c|{drop(c.borrow_mut().take());});}
    fn bench(n:u32)->u64 {let s=native::open();let mut sum=0u64;for _ in 0..n {sum=sum.wrapping_add(s.value());}sum}
    fn bench_record(n:u32)->u64 {let s=native::open();let mut sum=0u64;for _ in 0..n {let r=s.inspect();assert_eq!(r.label,"cavetto");sum=sum.wrapping_add(r.value);}sum}
}
export!(Component);
