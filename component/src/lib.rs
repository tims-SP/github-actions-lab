wit_bindgen::generate!({path:"wit",world:"probe"});
use cavetto::semantic_probe::native;
struct Component;
impl Guest for Component {
    fn verify()->u32 {
        let c=native::create_cancellation();
        let sub=c.subscribe();
        let mut mask=0;
        if !c.cancelled() {mask|=1;}
        c.cancel();
        if c.cancelled() && sub.count()==1 {mask|=2;}
        drop(sub);
        drop(c);
        let task=native::start_read(false);
        let mut s=0;
        for _ in 0..10 { s=task.poll(); if s!=0{break;} }
        if s==1 && task.data()==b"cavetto" {mask|=4;}
        drop(task);
        let task=native::start_read(true);
        for _ in 0..10 {s=task.poll(); if s!=0{break;}}
        if s==2 {mask|=8;}
        drop(task);
        mask
    }
    fn bench(n:u32)->u32 {
        let c=native::create_cancellation();let mut sum=0;
        for _ in 0..n {sum+=c.cancelled() as u32;}
        sum
    }
}
export!(Component);
