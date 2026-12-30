wit_bindgen::generate!({path:"wit",world:"probe"});
use webidl::pkg::default::*;
struct G;
impl Guest for G {
 fn verify()->u32{
  let encoder=make_encoder();assert_eq!(encoder.encoding(),"utf-8");
  let bytes=encoder.encode(Some("cavetto Ω"));
  assert_eq!(bytes.values(),"cavetto Ω".as_bytes());assert_eq!(bytes.length(),10);
  assert_eq!(bytes.at(-1),Some(169));assert_eq!(bytes.byte_length(),10);
  assert_eq!(bytes.byte_offset(),0);assert_eq!(bytes.get_index(0),99);
  let buf=bytes.buffer();assert_eq!(buf.byte_length(),10);
  let a=ArrayBuffer::new(8,None);assert_eq!(a.byte_length(),8);
  let b=a.slice(2,Some(5));assert_eq!(b.byte_length(),3);drop(a);drop(b);
  let arr=Uint8Array::new(Some(Uint8ArrayConstructorOptions::Length(4)));
  arr.set_index(0,11);assert_eq!(arr.get_index(0),11);
  arr.set(Uint8ArraySetSrc::List(vec![1,2,3]),1);assert_eq!(arr.values(),[11,1,2,3]);
  let filled=arr.fill(5,Some(1),Some(3));assert_eq!(filled.values(),[11,5,5,3]);
  let moved=arr.copy_within(1,0,Some(2));assert_eq!(moved.values(),[11,11,5,3]);
  let part=arr.slice(0,2);let view=arr.subarray(0,2);arr.set_index(0,9);
  assert_eq!(part.values(),[11,11]);assert_eq!(view.values(),[9,11]);
  drop(view);drop(part);drop(moved);drop(filled);drop(arr);drop(buf);drop(bytes);drop(encoder);
  19
 }
}
export!(G);
