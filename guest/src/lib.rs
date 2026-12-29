wit_bindgen::generate!({path:"../wit",world:"provider-test"});
use cavetto::native::probe;
#[unsafe(no_mangle)]
pub extern "C" fn verify()->u32{
    let a=probe::monotonic_ns();let b=probe::monotonic_ns();
    let mut mask=0;if b>=a&&b>0{mask|=1;}
    if probe::cpu_count()>0{mask|=2;}
    if probe::platform_probe()>0{mask|=4;}
    let text=probe::platform_info();if !text.is_empty()&&text.len()<4096{mask|=8;}
    if probe::checksum(&[2,4,6,8,10])==30{mask|=16;}
    mask
}
#[unsafe(no_mangle)]
pub extern "C" fn bench(n:u32,which:u32)->u64{
    let mut x=0u64;
    for _ in 0..n {x=x.wrapping_add(match which {0=>probe::monotonic_ns(),1=>probe::cpu_count() as u64,2=>probe::platform_probe() as u64,3=>probe::platform_info().len() as u64,_=>probe::checksum(&[2,4,6,8,10]) as u64});}
    x
}
