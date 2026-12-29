use objc2::MainThreadMarker;
use objc2_foundation::NSString;
fn main() {
    assert!(MainThreadMarker::new().is_some());
    assert!(std::thread::spawn(|| MainThreadMarker::new().is_none()).join().unwrap());
    let s = NSString::from_str("Cavetto");
    let r = s.clone();
    drop(s);
    assert_eq!(r.to_string(), "Cavetto");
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
