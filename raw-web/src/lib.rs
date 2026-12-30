wit_bindgen::generate!({path:"wit",world:"probe"});
use webidl::pkg::default::*;
struct G;
impl Guest for G {
 fn verify()->u32{
  let encoder=make_encoder();assert_eq!(encoder.encoding(),"utf-8");
  let bytes=encoder.encode(Some("cavetto Ω"));drop(bytes);drop(encoder);
  let a=ArrayBuffer::new(8,None);assert_eq!(a.byte_length(),8);
  let b=a.slice(2,Some(5));assert_eq!(b.byte_length(),3);drop(a);drop(b);
  5
 }
}
export!(G);
