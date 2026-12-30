"""Generate a deliberately bounded Canonical ABI descriptor from the exact WIT.
No per-function lowering code. Reject unsupported syntax/types. Layouts follow
memory32 Canonical ABI. Business operations remain separate.
"""
import re,json,pathlib
s=pathlib.Path("wit/probe.wit").read_text()
module=re.search(r"package (\S+)@([^;]+);",s)
pkg,ver=module.groups()
interface=re.search(r"interface ([-\w]+) \{(.*?)\n\}",s,re.S)
name,body=interface.groups()
module=f"{pkg}/{name}@{ver}"
rs=re.findall(r"resource ([-\w]+);",body)
records={}
for n,f in re.findall(r"record ([-\w]+) \{([^}]+)\}",body):
 records[n]=[x.strip().split(": ")[1] for x in f.split(",")]
def split(s):
 out=[];depth=0;start=0
 for i,c in enumerate(s):
  if c=="<":depth+=1
  elif c==">":depth-=1
  elif c=="," and depth==0:out.append(s[start:i].strip());start=i+1
 if s[start:].strip():out.append(s[start:].strip())
 return out
def typ(t):
 if t in ("s32","u32","s64","u64"):return {"kind":t,"flat":["i64" if t.endswith("64") else "i32"],"size":int(t[1:])//8,"align":int(t[1:])//8}
 if t in ("string","list<u8>"):return {"kind":t,"flat":["i32","i32"],"size":8,"align":4}
 if t in rs or (t.startswith("borrow<") and t[7:-1] in rs):
  return {"kind":"handle","resource":rs.index(t if t in rs else t[7:-1])+1,"flat":["i32"],"size":4,"align":4}
 if t in records:
  fields=[typ(x) for x in records[t]];offsets=[];size=0
  for f in fields:
   size=(size+f["align"]-1)//f["align"]*f["align"];offsets.append(size);size+=f["size"]
  align=max(x["align"] for x in fields);size=(size+align-1)//align*align
  return {"kind":"record","fields":fields,"offsets":offsets,"flat":sum((x["flat"] for x in fields),[]),"size":size,"align":align}
 if t.startswith("result<"):
  a,b=map(typ,split(t[7:-1]));align=max(a["align"],b["align"]);off=align
  return {"kind":"result","ok":a,"err":b,"offset":off,"size":off+max(a["size"],b["size"]),"align":align,"flat":["i32","indirect"]}
 if t=="void":return {"kind":"void","flat":[],"size":0,"align":1}
 raise ValueError(t)
funcs=[]
for line in body.strip().splitlines():
 line=line.strip()
 if line.startswith(("resource ","record ")):continue
 m=re.fullmatch(r"([-\w]+): func\((.*?)\)(?: -> (.*?))?;",line);assert m,line
 n,args,ret=m.groups();params=[typ(x.split(": ",1)[1]) for x in split(args)]
 funcs.append((n,params,typ(ret or "void")))
for r in rs:funcs.append((f"[resource-drop]{r}",[typ(r)],typ("void")))
def enum(k):return re.sub("[^a-z0-9]+","_",k.lower()).strip("_").upper()
def ct(t):
 k=t["kind"];mapping={"s32":"T32","u32":"T32","s64":"T64","u64":"T64","string":"STR","list<u8>":"BYTES","handle":"HANDLE","void":"VOID","record":"REC","result":"RESULT"}
 if k=="record":
  assert len(t["fields"])==2 and all(x["kind"] in ("s64","u64") for x in t["fields"]) and t["offsets"]==[0,8]
 if k=="result":
  assert t["err"]["kind"] in ("s32","u32") and t["ok"]["kind"] in ("s32","u32","record")
  return '{RESULT,%d,%d,%d}'%(t["offset"],t["size"],1 if t["ok"]["kind"]=="record" else 0)
 return '{%s,%d,%d,0}'%(mapping[k],t.get("resource",0),t["size"])
h=['/* GENERATED from wit/probe.wit; do not edit */','#define IMPORT_MODULE "'+module+'"','enum Op { '+', '.join('OP_'+enum(f[0]) for f in funcs)+' };','static const Desc descs[]={']
out=[]
for n,ps,r in funcs:
 flat=sum((x["flat"] for x in ps),[]);ret=r['flat']
 indirect=len(ret)>1
 if indirect:flat+=['i32'];ret=[]
 assert len(ps)<=3 and len(flat)<=6 and len(ret)<=1
 out.append({"name":n,"params":ps,"result":r,"core_params":flat,"core_results":ret})
 h.append('  {"%s",OP_%s,%d,%d,%d,{%s},%s,{%s},{%s}},'%(n,enum(n),len(ps),len(flat),len(ret),','.join(map(ct,ps)) or '{0}',ct(r),','.join('WASM_'+x.upper() for x in flat) or '0',','.join('WASM_'+x.upper() for x in ret) or '0'))
h.append('};')
pathlib.Path("generated").mkdir(exist_ok=True)
pathlib.Path("generated/abi.h").write_text('\n'.join(h)+'\n')
pathlib.Path("generated/abi.json").write_text(json.dumps({"module":module,"functions":out},indent=2))
print("GENERATED",module,len(funcs),"core imports from WIT")
