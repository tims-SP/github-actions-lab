wit_bindgen::generate!({path:"../wit",world:"probe"});
use cavetto::generated::native::*;
use std::cell::RefCell;
thread_local!{static T:RefCell<Option<Task>>=const{RefCell::new(None)};}
struct Component;
impl Guest for Component {
@GUEST_TESTS@
    fn task_start()->u32 {T.with(|cell|{let t=@ASYNC@(@ASYNC_ARG@);let status=task_poll(&t);*cell.borrow_mut()=Some(t);status})}
    fn task_poll()->u32{T.with(|c|task_poll(c.borrow().as_ref().unwrap()))}
    fn task_cancel(){T.with(|c|task_cancel(c.borrow().as_ref().unwrap()))}
    fn task_drop(){T.with(|c|{drop(c.borrow_mut().take());})}
}
export!(Component);
