"""Render shared descriptors from official wit-parser JSON. No WIT parsing."""
import json,re,pathlib
p=pathlib.Path("generated")
ir=json.loads((p/"official.json").read_text())
def enum(k):return re.sub("[^a-z0-9]+","_",k.lower()).strip("_").upper()
def ct(t):
 k=t["kind"];mapping={"s32":"T32","u32":"T32","s64":"T64","u64":"T64","string":"STR","list<u8>":"BYTES","handle":"HANDLE","void":"VOID","record":"REC","result":"RESULT"}
 if k=="record":
  assert len(t["fields"])==2 and all(x["kind"] in ("s64","u64") for x in t["fields"]) and t["offsets"]==[0,8]
 if k=="result":
  assert t["err"]["kind"] in ("s32","u32") and t["ok"]["kind"] in ("s32","u32","record")
  if t["ok"]["kind"]=="record":ct(t["ok"])
  return '{RESULT,%d,%d,%d}'%(t["offset"],t["size"],1 if t["ok"]["kind"]=="record" else 0)
 return '{%s,%d,%d,0}'%(mapping[k],t.get("resource",0),t["size"])
h=['/* GENERATED from wit/probe.wit; do not edit */','#define IMPORT_MODULE "'+ir["module"]+'"','enum Op { '+', '.join('OP_'+enum(f["name"]) for f in ir["functions"])+' };','static const Desc descs[]={']
for f in ir["functions"]:
 n,ps,r,flat,ret=(f[k] for k in ("name","params","result","core_params","core_results"))
 assert len(ps)<=3 and len(flat)<=6 and len(ret)<=1
 h.append('  {"%s",OP_%s,%d,%d,%d,{%s},%s,{%s},{%s}},'%(n,enum(n),len(ps),len(flat),len(ret),','.join(map(ct,ps)) or '{0}',ct(r),','.join('WASM_'+x.upper() for x in flat) or '0',','.join('WASM_'+x.upper() for x in ret) or '0'))
h.append('};')
(p/"abi.h").write_text('\n'.join(h)+'\n');(p/"abi.json").write_text(json.dumps(ir,indent=2))
print("PASS_OFFICIAL_RENDER",len(ir["functions"]))
