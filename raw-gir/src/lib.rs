wit_bindgen::generate!({path:"wit",world:"probe"});
use cavetto::gio_probe::native::*;
struct G;
impl Guest for G{
 fn verify()->u32{
  let raw=b"fixture.txt";let f=file_new_for_path(raw);
  let p=file_get_path(&f).unwrap();assert!(p.ends_with(raw));
  assert_eq!(file_get_basename(&f).unwrap(),raw);
  let c=cancellable_new();assert!(!cancellable_is_cancelled(&c));
  assert!(file_query_exists(&f,Some(&c)));
  let stream=file_read(&f,Some(&c)).unwrap();
  let info=file_info_for(&f).unwrap();assert_eq!(file_info_get_size(&info),7);assert_eq!(file_info_get_name(&info),raw);
  let view=file_stream_view(&stream);drop(stream);drop(f);
  assert!(input_stream_close(&view,None).unwrap());drop(view);
  cancellable_cancel(&c);assert!(cancellable_is_cancelled(&c));
  let missing=file_new_for_path(b"missing.txt");assert!(file_read(&missing,None).is_err());
  11
 }
}
export!(G);
