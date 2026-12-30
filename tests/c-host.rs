fn direct_scalar(f:&Native,n:u32)->u64{(0..n).map(|_|black_box(unsafe{(f.sqlite3_libversion_number)()}) as u64).sum()}
fn direct_complex(f:&Native,n:u32)->u64{let mut sum=0;for _ in 0..n{let s=unsafe{(f.sqlite3_libversion)()};assert!(!s.is_null());sum+=black_box(unsafe{CStr::from_ptr(s)}.to_bytes().len()) as u64;unsafe{(f.free)(s)};}sum}
