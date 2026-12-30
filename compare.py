import json,pathlib
p=pathlib.Path("generated")
old=json.loads((p/"abi.json").read_text());new=json.loads((p/"official.json").read_text())
def strip(x):
 if isinstance(x,dict):return {k:strip(v) for k,v in x.items() if k!="flat"}
 if isinstance(x,list):return [strip(v) for v in x]
 return x
a,b=strip(old),strip(new)
assert a["module"]==b["module"],(a["module"],b["module"])
aa={f["name"]:f for f in a["functions"]};bb={f["name"]:f for f in b["functions"]}
assert aa.keys()==bb.keys(),(aa.keys(),bb.keys())
for name in aa:assert aa[name]==bb[name],(name,aa[name],bb[name])
print("PASS_OFFICIAL_DESCRIPTOR_EQUIVALENCE",len(aa))
