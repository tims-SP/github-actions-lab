wit_bindgen::generate!({path:"../wit",world:"probe"});
use cavetto::generated::native::*;
use std::cell::RefCell;
thread_local!{static T:RefCell<Option<Task>>=const{RefCell::new(None)};}
struct Component;
impl Guest for Component {
    fn verify()->u32{
        assert!(sqlite3_libversion_number()>3_000_000);assert!(sqlite3_threadsafe()>=0);
        assert!(!sqlite3_libversion().is_empty());assert!(!sqlite3_errstr(1).is_empty());assert!(!zlib_version().is_empty());
        let db=db_open(":memory:");assert_eq!(db_exec_count(&db,"SELECT 1 UNION ALL SELECT 2").unwrap(),2);assert!(db_exec_count(&db,"select definitely_missing_table from x").is_err());drop(db);
        let r=sqlite_status(0,0).unwrap();assert!(r.current>=0&&r.high>=r.current);
        assert!(sqlite3_sleep(1)>=1);assert!(compress_bound(1024)>=1024);assert_eq!(crc32(0,b"cavetto"),1532380944);
        12
    }
    fn bench(n:u32)->u64{(0..n).map(|_|sqlite3_libversion_number() as u64).sum()}
    fn bench_complex(n:u32)->u64{(0..n).map(|_|sqlite3_libversion().len() as u64).sum()}

    fn task_start()->u32 {T.with(|cell|{let t=sqlite3_sleep_async(100);let status=task_poll(&t);*cell.borrow_mut()=Some(t);status})}
    fn task_poll()->u32{T.with(|c|task_poll(c.borrow().as_ref().unwrap()))}
    fn task_cancel(){T.with(|c|task_cancel(c.borrow().as_ref().unwrap()))}
    fn task_drop(){T.with(|c|{drop(c.borrow_mut().take());})}
}
export!(Component);
