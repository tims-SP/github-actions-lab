    fn verify()->u32{
        assert!(ns_thread_is_main_thread());let _=ns_thread_is_multi_threaded();assert!(ns_date_time_interval_since_reference_date()>0.);
        let t=text_new("Cavetto\nWASM");assert_eq!(text_length(&t),12);assert_eq!(text_utf8(&t),"Cavetto\nWASM");
        let prefix=text_new("Cav");assert!(text_prefix(&t,&prefix));let needle=text_new("WASM");
        let r=text_range(&t,&needle);assert_eq!((r.location,r.length),(8,4));
        let lower=text_lower(&t);assert_eq!(text_utf8(&lower),"cavetto\nwasm");
        assert_eq!(text_lines(&t).unwrap(),2);drop(lower);drop(needle);drop(prefix);drop(t);
        let p=process_open();assert!(process_cpus(&p)>0);assert!(process_memory(&p)>0);drop(p);
        ns_thread_sleep_for_time_interval(0.001);
        14
    }
    fn bench(n:u32)->u64{(0..n).map(|_|ns_thread_is_main_thread() as u64).sum()}
    fn bench_complex(n:u32)->u64{let t=text_new("cavetto");(0..n).map(|_|text_utf8(&t).len() as u64).sum()}
