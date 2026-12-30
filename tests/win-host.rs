fn direct_scalar(f:&Native,n:u32)->u64{(0..n).map(|_|black_box(unsafe{(f.get_current_process_id)()}) as u64).sum()}
fn direct_complex(f:&Native,n:u32)->u64{let mut sum=0;for _ in 0..n{let mut v=NativeFileTime::default();assert_eq!(unsafe{(f.get_system_time_as_file_time)(&mut v)},0);sum+=black_box(v.high) as u64;}sum}
