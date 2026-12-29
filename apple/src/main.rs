use objc2::MainThreadMarker;
use objc2_foundation::{NSString, NSNotificationCenter, NSNotification, NSOperationQueue, NSProcessInfo};
use block2::RcBlock;
use std::sync::{Arc,atomic::{AtomicU32,Ordering}};
use std::ptr::NonNull;
fn main() {
    assert!(MainThreadMarker::new().is_some());
    assert!(std::thread::spawn(|| MainThreadMarker::new().is_none()).join().unwrap());
    let s = NSString::from_str("Cavetto");
    let r = s.clone();
    drop(s);
    assert_eq!(r.to_string(), "Cavetto");
    assert!(NSProcessInfo::processInfo().activeProcessorCount() > 0);
    let center=NSNotificationCenter::new();
    let label=NSString::from_str("cavetto-semantic-lab");
    let count=Arc::new(AtomicU32::new(0));
    let counter=count.clone();
    let block=RcBlock::new(move |_:NonNull<NSNotification>| {counter.fetch_add(1,Ordering::SeqCst);});
    let observer=unsafe { center.addObserverForName_object_queue_usingBlock(Some(&label),None,None,&block) };
    unsafe {center.postNotificationName_object(&label,None)};
    assert_eq!(count.load(Ordering::SeqCst),1);
    unsafe {center.removeObserver((*observer).as_ref());center.postNotificationName_object(&label,None)};
    assert_eq!(count.load(Ordering::SeqCst),1);
    let queue=NSOperationQueue::new();
    let done=Arc::new(AtomicU32::new(0));
    let done2=done.clone();
    let work=RcBlock::new(move || {if MainThreadMarker::new().is_none(){done2.store(1,Ordering::SeqCst);}});
    unsafe {queue.addOperationWithBlock(&work)};
    queue.waitUntilAllOperationsAreFinished();
    assert_eq!(done.load(Ordering::SeqCst),1);
    println!("PASS objc2 native notification unsubscribe + complex object + worker operation");
    let mut samples = Vec::new();
    for _ in 0..7 {
        let now = std::time::Instant::now();
        let mut sum=0usize;
        for _ in 0..1_000_000 { sum += std::hint::black_box(unsafe { r.length() }); }
        assert_eq!(sum,7_000_000);
        samples.push(now.elapsed().as_nanos() as f64/1_000_000.);
    }
    println!("PASS objc2 native Retained clone/drop + thread marker ns/call={samples:?}");
}
