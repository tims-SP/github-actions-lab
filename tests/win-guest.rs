    fn verify()->u32{
        assert!(get_current_process_id()>0);assert!(get_current_thread_id()>0);assert!(get_tick_count64()>0);
        let _=get_last_error();let _=get_current_processor_number();
        let stamp=get_system_time_as_file_time();assert!(stamp.high>0);
        let e=event_new(false,false);assert_eq!(event_wait(&e,0),258);assert!(event_set(&e));assert_eq!(event_wait(&e,0),0);
        assert!(event_reset(&e));assert_eq!(event_wait(&e,0),258);drop(e);
        assert_eq!(locale_count().unwrap(),1);sleep(1);
        13
    }
    fn bench(n:u32)->u64{(0..n).map(|_|get_current_process_id() as u64).sum()}
    fn bench_complex(n:u32)->u64{(0..n).map(|_|get_system_time_as_file_time().high as u64).sum()}
