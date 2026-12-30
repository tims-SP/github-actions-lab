"""One conservative native signature -> WIT + native C/ObjC shim + typed Rust Host generator.
No per-operation handwritten Host bodies. Semantic policy remains explicit data."""
import json, pathlib, re, sys, hashlib
P=pathlib.Path(__file__).resolve().parent
plat=sys.argv[1]; meta=json.loads(pathlib.Path(sys.argv[2]).read_text())
out=pathlib.Path(sys.argv[3]);out.mkdir(parents=True,exist_ok=True)
cfg=json.loads((P/'config/policy.json').read_text())[plat]
wanted=json.loads((P/'config/selection.json').read_text())[plat]
resources=cfg['resources']; records={}; selectors=[]; coverage=[]
# Fixed-width normalized ABI, width of C long in this fixture derived by LP64 mac/Linux target.
SC={"u8":("uint8_t","u8"),"s8":("int8_t","i8"),"u16":("uint16_t","u16"),"s16":("int16_t","i16"),
    "u32":("uint32_t","u32"),"s32":("int32_t","i32"),"u64":("uint64_t","u64"),"s64":("int64_t","i64"),
    "f32":("float","f32"),"f64":("double","f64"),"bool":("uint8_t","u8"),"void":("void","()")}
ALIASES={"Void":"void","void":"void","Boolean":"bool","bool":"bool","BOOL":"bool","Byte":"u8","SByte":"s8",
 "UInt16":"u16","Int16":"s16","UInt32":"u32","Int32":"s32","UInt64":"u64","Int64":"s64","Single":"f32","Double":"f64",
 "int":"s32","unsigned int":"u32","long long":"s64","unsigned long long":"u64","long":"s64","unsigned long":"u64",
 "short":"s16","unsigned short":"u16","float":"f32","double":"f64","NSUInteger":"u64","NSInteger":"s64","NSTimeInterval":"f64",
 "uLong":"u64","uInt":"u32","sqlite3_int64":"s64","WIN32_ERROR":"u32","WAIT_EVENT":"u32"}
def norm(t,canon=None):
 t=t.strip()
 return ALIASES.get(t) or ALIASES.get(canon or "")
def kebab(x):
 x=re.sub(r'([A-Z]+)([A-Z][a-z])',r'\1-\2',x)
 x=re.sub(r'([a-z0-9])([A-Z])',r'\1-\2',x)
 return re.sub('[^a-z0-9]+','-',x.lower()).strip('-')
def name_for(k,m):return kebab((m.get("owner")+"-" if m.get("owner") else "")+m["name"])
def snake(s):return s.replace("-","_")
def pascal(s):return "".join(x.capitalize() for x in s.split("-"))
def wit_type(t):return "borrow<"+t.split(":")[1]+">" if t.startswith("borrow:") else "list<u8>" if t=="list:u8" else t
def rust_type(t):
 if t.startswith("borrow:"):return "Resource<"+pascal(t.split(":")[1])+">"
 if t in resources or t=="task":return "Resource<"+pascal(t)+">"
 if t=="string":return "String"
 if t=="list:u8":return "Vec<u8>"
 if t=="bool":return "bool"
 if t in SC:return SC[t][1]
 return pascal(t)
def low_param(t,i):
 if t.startswith("borrow:"):return [("uintptr_t","usize",f"a{i}")]
 if t=="string":return [("const char*","*const c_char",f"a{i}")]
 if t=="list:u8":return [("const uint8_t*","*const u8",f"a{i}"),("uint32_t","u32",f"a{i}_len")]
 return [(SC[t][0],SC[t][1],f"a{i}")]
def native_call(m,p,args):
 if m["kind"]=="function":return m["name"]+"("+", ".join(args)+")"
 recv=m["owner"] if m["kind"]=="objc-class" else f"(__bridge {m['owner']}*)(void*)a{p['receiver']}"
 if m["kind"]=="objc-instance":recv=f"({recv})"
 chunks=m["name"].split(":")
 assert m["name"].count(":")==len(args),(m,args)
 parts=" ".join(f"{chunks[i]}:{a}" for i,a in enumerate(args)) if args else m["name"]
 return f"[{recv} {parts}]"
for key in wanted:
 m=meta["methods"].get(key);p=dict(cfg["apis"].get(key,{}))
 if m is None:
  coverage.append({"api":key,"status":"missing"});continue
 native_ret=norm(m["ret"],m.get("ret_canonical"));native_args=[norm(a["type"],a.get("canonical")) for a in m["args"]]
 strict=native_ret is not None and all(a is not None and a!="void" for a in native_args) and m["kind"]!="objc-instance"
 mode=p.get("mode","scalar")
 if mode=="reject":
  coverage.append({"api":key,"status":"blocked","reason":p["reason"],"strict_scalar":strict});continue
 if mode=="destructor":
  assert p["native_args"]==len(m["args"])
  coverage.append({"api":key,"status":"resource-destructor","strict_scalar":strict,"policy":p});continue
 if "params" not in p:
  if not strict:
   coverage.append({"api":key,"status":"blocked","reason":"unmapped native signature","strict_scalar":strict});continue
  p["params"]=[[f"arg{i}",t] for i,t in enumerate(native_args)]
 if "native_args" in p:assert p["native_args"]==len(m["args"]),(key,m["args"])
 p["mode"]=mode;p["name"]=p.get("name",name_for(key,m));p["ret"]=p.get("ret",native_ret)
 if mode=="string":p["ret"]="string"
 if mode in ("new","new-out"):p["ret"]=p["resource"]
 if mode in ("record-out","record-return","out-params"):
  records[p["record"]]=p["fields"];p["ret"]=p["record"]
  # Resolved actual native struct fields cross-check where metadata has the record.
  if "native_record" in p:
   nt=meta.get("types",{}).get(p["native_record"]) or meta.get("types",{}).get("_"+p["native_record"])
   if nt:
    native_fields={f["name"]:norm(f["type"]) for f in nt.get("fields",[])}
    for field,_,typ in p["fields"]:assert native_fields.get(field)==typ,(key,field,native_fields)
 if mode in ("callback-count","block-count"):p["ret"]="u32"
 p["fallible"]=mode in ("callback-count","block-count","out-params")
 selectors.append((key,m,p))
 coverage.append({"api":key,"status":"generated","strict_scalar":strict,"policy_used":bool(cfg["apis"].get(key)),"signature":m,"mode":mode,"export":p["name"]})
assert any(p["async"] for _,_,p in selectors if "async" in p)
# Emit WIT and native wrappers. C declarations are compiler-checked against original headers.
w=["package cavetto:generated@0.1.0;","interface native {"]
for r in resources:w.append(f"  resource {r};")
w.append("  resource task;")
for r,fs in records.items():w.append("  record "+r+" { "+", ".join(f"{n}: {t}" for _,n,t in fs)+" }")
for _,m,p in selectors:
 ret=p["ret"];retstr=wit_type(ret) if ret!="void" else ""
 if p["fallible"]:retstr=f"result<{retstr}, s32>"
 ps=", ".join(f"{n}: {wit_type(t)}" for n,t in p["params"])
 w.append(f"  {p['name']}: func({ps})"+(f" -> {retstr}" if retstr else "")+";")
 if p.get("async"):w.append(f"  {p['name']}-async: func({ps}) -> task;")
w+=["  task-poll: func(task: borrow<task>) -> u32;","  task-cancel: func(task: borrow<task>);","}","world probe {","  import native;","  export verify: func() -> u32;","  export bench: func(n: u32) -> u64;","  export bench-complex: func(n: u32) -> u64;","  export task-start: func() -> u32;","  export task-poll: func() -> u32;","  export task-cancel: func();","  export task-drop: func();","}"]
(out/"wit").mkdir(exist_ok=True);(out/"wit/probe.wit").write_text("\n".join(w)+"\n")
headers={"c":"#include <sqlite3.h>\n#include <zlib.h>","win":"#define WIN32_LEAN_AND_MEAN\n#include <windows.h>","apple":"#import <Foundation/Foundation.h>"}
native=[headers[plat],"#include <stdint.h>","#include <string.h>","#include <stdlib.h>",
"#ifdef _WIN32\n#define EXPORT __declspec(dllexport)\n#else\n#define EXPORT __attribute__((visibility(\"default\")))\n#endif",
"static char* lab_copy(const char* p){if(!p)return NULL;size_t n=strlen(p)+1;char* q=(char*)malloc(n);if(q)memcpy(q,p,n);return q;}",
"EXPORT void lab_free(char* p){free(p);}"]
rust_fields=["    free: unsafe extern \"C\" fn(*mut c_char),"];rust_records=[];impls=[];drop_impls=[];resource_structs=[]
def add_native_field(n,params,ret):
 rust_fields.append(f'    {n}: unsafe extern "C" fn({", ".join(t for _,t,_ in params)}) -> {ret},')
def emit_fn(n,params,ret,body):
 sig=", ".join(f"{ct} {arg}" for ct,_,arg in params) or "void"
 if plat=="apple":body="@autoreleasepool { "+body+" }"
 native.append(f"EXPORT {ret} lab_{n}({sig}) {{ {body} }}")
for r,fs in records.items():
 n=snake(r);native.append("typedef struct { "+" ".join(f"{SC[t][0]} {snake(f)};" for _,f,t in fs)+f" }} lab_{n}_record;")
 rust_records.append(f"#[repr(C)] #[derive(Default)] struct Native{pascal(r)} {{ "+", ".join(f"{snake(f)}: {SC[t][1]}" for _,f,t in fs)+" }")
for r,info in resources.items():
 n=snake(r);ty=pascal(r);resource_structs.append(f"pub struct {ty}(usize);")
 d=info["drop"]
 if d=="objc-release":body="if(a0) { CFBridgingRelease((void*)a0); }"
 else:
  assert d in meta["methods"],d
  body=f"(void){d}(({info['native']})a0);"
 emit_fn("drop_"+n,[("uintptr_t","usize","a0")],"void",body);add_native_field("drop_"+n,[("uintptr_t","usize","a0")],"()")
 drop_impls.append(f"impl Host{ty} for State {{ fn drop(&mut self, value: Resource<{ty}>) -> Result<()> {{ let raw=self.table.delete(value)?.0;unsafe{{(self.f.drop_{n})(raw)}};self.active-=1;Ok(()) }} }}")
for _,m,p in selectors:
 n=snake(p["name"]);mode=p["mode"];ret=p["ret"];ps=p["params"]
 params=[x for i,(_,t) in enumerate(ps) for x in low_param(t,i)]
 callargs=p.get("call",[f"a{i}" for i in range(len(ps)) if i!=p.get("receiver")])
 if mode=="record-out":callargs=["&raw"]
 if mode=="block-count":callargs=["^("+", ".join(f"{t} x{i}" for i,t in enumerate(p["block_args"]))+"){ count++; }"]
 if mode=="callback-count":
  cb=p["callback"];cbn="callback_"+n;native.append(f"static {cb['return']} {cb['cc']} {cbn}("+", ".join(f"{t} x{i}" for i,t in enumerate(cb["args"]))+"){ uint32_t* counter=(uint32_t*)(uintptr_t)x"+str(cb["context"])+";(*counter)++;return "+cb["continuation"]+";}")
  callargs=[a.replace("LAB_CALLBACK",cbn) for a in callargs]
 expr=native_call(m,p,callargs)
 if mode=="scalar" or mode=="bytes":
  c_ret,r_ret=SC[ret]
  body=(expr+";") if ret=="void" else f"return ({c_ret})({expr});"
 elif mode=="string":c_ret,r_ret="char*","*mut c_char";body=f"return lab_copy({expr});"
 elif mode=="new":
  c_ret,r_ret="uintptr_t","usize"
  body=f"return (uintptr_t)(__bridge_retained void*)({expr});" if plat=="apple" else f"return (uintptr_t)({expr});"
 elif mode=="new-out":
  c_ret,r_ret="uintptr_t","usize";res=resources[p["resource"]]
  body=f"{res['native']} raw=NULL;int rc={expr};if(rc){{if(raw){res['drop']}(raw);return 0;}}return (uintptr_t)raw;"
 elif mode in ("record-out","record-return","out-params"):
  rt="lab_"+snake(ret)+"_record";params.append((rt+"*","*mut Native"+pascal(ret),"out"))
  c_ret,r_ret="int32_t","i32"
  fs=p["fields"]
  if mode=="out-params":
   body=" ".join(f"{t} v{i}=0;" for i,t in enumerate(p["native_out_types"]))+f"int rc={expr};if(rc)return rc;"
   body+="".join(f"out->{snake(f)}=({SC[t][0]})v{i};" for i,(_,f,t) in enumerate(fs))+"return 0;"
  else:
   body=f"{p['native_record']} raw;" + (f"{expr};" if mode=="record-out" else f"raw={expr};")
   body+="".join(f"out->{snake(f)}=({SC[t][0]})raw.{field};" for field,f,t in fs)+"return 0;"
 elif mode in ("callback-count","block-count"):
  params.append(("uint32_t*","*mut u32","out"));c_ret,r_ret="int32_t","i32"
  body=f"uint32_t count=0;int rc={expr};*out=count;return {p['status']};" if mode=="callback-count" else f"__block uint32_t count=0;{expr};*out=count;return 0;"
 else:raise ValueError(mode)
 emit_fn(n,params,c_ret,body);add_native_field(n,params,r_ret)
 # Host typed conversion. Native callback and native object releases generated above.
 args=[];conv=[]
 for i,(_,t) in enumerate(ps):
  if t.startswith("borrow:"):conv.append(f"let a{i}=self.table.get(&v{i})?.0;");args.append(f"a{i}")
  elif t=="string":conv.append(f"let a{i}=CString::new(v{i})?;");args.append(f"a{i}.as_ptr()")
  elif t=="list:u8":args.extend([f"v{i}.as_ptr()",f"u32::try_from(v{i}.len())?"])
  elif t=="bool":args.append(f"u8::from(v{i})")
  else:args.append(f"v{i}")
 pre=("self.guard()?;" if p.get("guard") else "")+"".join(conv)
 rett=rust_type(ret);rett=f"std::result::Result<{rett},i32>" if p["fallible"] else rett
 call=f"unsafe{{(self.f.{n})("+",".join(args)+")}"
 if mode in ("record-out","record-return","out-params"):
  rec="Native"+pascal(ret)
  call=f"unsafe{{(self.f.{n})("+",".join(args+["&mut raw"])+")}"
  obj=pascal(ret)+"{"+",".join(f"{snake(f)}:raw.{snake(f)}" for _,f,t in records[ret])+"}"
  tail=f"let mut raw={rec}::default();let rc={call};"
  tail+=f"if rc!=0{{return Ok(Err(rc));}}Ok(Ok({obj}))" if p["fallible"] else f"if rc!=0{{return Err(wasmtime::Error::msg(\"native record failed\"));}}Ok({obj})"
 elif mode in ("callback-count","block-count"):
  call=f"unsafe{{(self.f.{n})("+",".join(args+["&mut count"])+")}"
  tail=f"let mut count=0u32;let rc={call};if rc==0{{Ok(Ok(count))}}else{{Ok(Err(rc))}}"
 elif ret in resources:tail=f"let raw={call};if raw==0{{return Err(wasmtime::Error::msg(\"native constructor failed\"));}}let h=self.table.push({pascal(ret)}(raw))?;self.active+=1;Ok(h)"
 elif ret=="string":tail=f"let raw={call};if raw.is_null(){{return Err(wasmtime::Error::msg(\"native string was null\"));}}let value=unsafe{{CStr::from_ptr(raw)}}.to_str().map(str::to_owned);unsafe{{(self.f.free)(raw)}};Ok(value?)"
 elif ret=="void":tail=call+";Ok(())"
 elif ret=="bool":tail="Ok("+call+"!=0)"
 else:tail="Ok("+call+")"
 sig=", ".join(f"v{i}: {rust_type(t)}" for i,(_,t) in enumerate(ps))
 impls.append(f"fn {n}(&mut self"+(", "+sig if sig else "")+f") -> Result<{rett}> {{ {pre}{tail} }}")
 if p.get("async"):
  assert all(t in SC for _,t in ps)
  args=[f"v{i}" for i in range(len(ps))]
  impls.append(f"fn {n}_async(&mut self, {sig}) -> Result<Resource<Task>> {{ let f=self.f.{n};let status=Arc::new(AtomicU32::new(0));let st=status.clone();let worker=std::thread::spawn(move||{{unsafe{{f({','.join(args)})}};let _=st.compare_exchange(0,1,Ordering::SeqCst,Ordering::SeqCst);}});let h=self.table.push(Task{{status,worker:Some(worker)}})?;self.active+=1;Ok(h) }}")
(out/"native.c").write_text("\n".join(native)+"\n")
# Generate host directly from normalized ABI. The only handwritten host code is generic runtime/benchmark scaffold.
fields="\n".join(rust_fields);loads=[]
for f in rust_fields:
 a=f.strip().split(":")[0];loads.append(f'            {a}: unsafe{{*lib.get(b"lab_{a}\\0")?}},')
mapping=",\n".join(f'        "cavetto:generated/native.{r}": {pascal(r)}' for r in resources)
host=(P/"templates/host.rs").read_text()
host=host.replace("@RESOURCE_STRUCTS@","\n".join(resource_structs)).replace("@NATIVE_RECORDS@","\n".join(rust_records)).replace("@FIELDS@",fields).replace("@LOADS@","\n".join(loads)).replace("@MAPPING@",mapping).replace("@HOST_IMPL@","\n".join(impls)).replace("@DROPS@","\n".join(drop_impls))
host=host.replace("@DIRECT_TESTS@",(P/f"tests/{plat}-host.rs").read_text()).replace("@GUARD@",snake(cfg["bench"]["guard"]))
(out/"host/src").mkdir(parents=True,exist_ok=True);(out/"host/src/main.rs").write_text(host);(out/"host/Cargo.toml").write_text((P/"templates/host.toml").read_text())
guest=(P/"templates/guest.rs").read_text().replace("@GUEST_TESTS@",(P/f"tests/{plat}-guest.rs").read_text()).replace("@ASYNC@",snake(cfg["bench"]["async"])+"_async").replace("@ASYNC_ARG@",cfg["bench"]["async_arg"])
(out/"guest/src").mkdir(parents=True,exist_ok=True);(out/"guest/src/lib.rs").write_text(guest);(out/"guest/Cargo.toml").write_text((P/"templates/guest.toml").read_text())
# Guest and host use one adjacent generated WIT directory, not source-authored signatures.
stats={"platform":plat,"selected":len(wanted),"extracted":len(set(wanted)&set(meta["methods"])),"strict_scalar":sum(bool(x.get("strict_scalar")) for x in coverage),"generated":sum(x["status"]=="generated" for x in coverage),"resource_destructor":sum(x["status"]=="resource-destructor" for x in coverage),"blocked":[x for x in coverage if x["status"] in ("blocked","missing")],"details":coverage,"policy_bytes":len(json.dumps(cfg,separators=(",",":"))),"generated_lines":{"wit":len(w),"native":len((out/"native.c").read_text().splitlines()),"host":len(host.splitlines())}}
(out/"coverage.json").write_text(json.dumps(stats,indent=2));print("GENERATION_RESULT",json.dumps({k:v for k,v in stats.items() if k!="details"}))
