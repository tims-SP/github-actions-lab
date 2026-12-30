use anyhow::{Result,bail};
use serde_json::{Value,json};
use std::{fs,collections::HashMap};
use wit_parser::{Resolve,SizeAlign,Type,TypeDefKind,Handle,Int,WorldItem,abi::{AbiVariant,WasmType}};
fn core(t:&WasmType)->&'static str{
 match t{WasmType::I32|WasmType::Pointer|WasmType::Length=>"i32",WasmType::I64|WasmType::PointerOrI64=>"i64",WasmType::F32=>"f32",WasmType::F64=>"f64"}
}
fn ty(r:&Resolve,sa:&SizeAlign,rs:&HashMap<String,usize>,t:Type)->Result<Value>{
 let mut v=match t{
 Type::U32=>json!({"kind":"u32"}),Type::S32=>json!({"kind":"s32"}),Type::U64=>json!({"kind":"u64"}),Type::S64=>json!({"kind":"s64"}),Type::String=>json!({"kind":"string"}),
 Type::Id(id)=>match &r.types[id].kind{
 TypeDefKind::Type(t)=>return ty(r,sa,rs,*t),
 TypeDefKind::Handle(Handle::Own(id)|Handle::Borrow(id))=>json!({"kind":"handle","resource":rs[r.types[*id].name.as_ref().unwrap()]}),
 TypeDefKind::List(Type::U8)=>json!({"kind":"list<u8>"}),
 TypeDefKind::Record(rec)=>{
  let fields=rec.fields.iter().map(|f|ty(r,sa,rs,f.ty)).collect::<Result<Vec<_>>>()?;
  let offsets=sa.field_offsets(rec.fields.iter().map(|f|&f.ty)).into_iter().map(|(o,_)|o.size_wasm32()).collect::<Vec<_>>();
  json!({"kind":"record","fields":fields,"offsets":offsets})
 },
 TypeDefKind::Result(res)=>{
  let (Some(ok),Some(err))=(res.ok,res.err) else{bail!("result without both payloads unsupported in fixture")};
  let offset=sa.payload_offset(Int::U8,[Some(&ok),Some(&err)]).size_wasm32();
  json!({"kind":"result","ok":ty(r,sa,rs,ok)?,"err":ty(r,sa,rs,err)?,"offset":offset})
 },
 k=>bail!("unsupported host semantic type {k:?}")
 },
 _=>bail!("unsupported host semantic type {t:?}")
 };
 v["size"]=json!(sa.size(&t).size_wasm32());v["align"]=json!(sa.align(&t).align_wasm32());Ok(v)
}
fn main()->Result<()>{
 let mut r=Resolve::default();let (pkg,_)=r.push_path("wit/probe.wit")?;
 let world=r.select_world(&[pkg],Some("probe"))?;
 r.generate_nominal_type_ids(world);
 let mut sa=SizeAlign::default();sa.fill(&r,world)?;
 let mut out=Vec::new();
 let items=&r.worlds[world].imports; if items.len()!=1{bail!("one imported interface expected")}
 let Some(WorldItem::Interface{id,..})=items.values().next() else{bail!("interface required")};
 let i=&r.interfaces[*id];let module=r.id_of(*id).unwrap();
 let resources=i.types.iter().filter(|(_,id)|matches!(r.types[**id].kind,TypeDefKind::Resource)).map(|(name,_)|name.clone()).collect::<Vec<_>>();
 let rs=resources.iter().enumerate().map(|(n,id)|(id.clone(),n+1)).collect::<HashMap<_,_>>();
 for (name,f) in &i.functions{
  let sig=r.wasm_signature(world,AbiVariant::GuestImport,f);
  if sig.indirect_params{bail!("indirect parameters not implemented in fixture")}
  let params=f.params.iter().map(|p|ty(&r,&sa,&rs,p.ty)).collect::<Result<Vec<_>>>()?;
  let ret=f.result.map(|t|ty(&r,&sa,&rs,t)).transpose()?.unwrap_or(json!({"kind":"void","size":0,"align":1}));
  out.push(json!({"name":name,"params":params,"result":ret,"core_params":sig.params.iter().map(core).collect::<Vec<_>>(),"core_results":sig.results.iter().map(core).collect::<Vec<_>>() }));
 }
 for name in resources{out.push(json!({"name":format!("[resource-drop]{name}"),"params":[{"kind":"handle","resource":rs[&name],"size":4,"align":4}],"result":{"kind":"void","size":0,"align":1},"core_params":["i32"],"core_results":[]}));}
 fs::create_dir_all("generated")?;fs::write("generated/official.json",serde_json::to_string_pretty(&json!({"module":module,"functions":out}))?)?;
 println!("PASS_OFFICIAL_WIT_PARSER functions={}",out.len());Ok(())
}
