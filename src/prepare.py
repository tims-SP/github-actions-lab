import json, pathlib, struct, hashlib, gzip, base64
d=pathlib.Path(__file__).resolve().parent.parent
apps=['feed-reader','staging-board','file-manager']
trace=json.loads((d/'results/v8/full-solid.json').read_text())['turns']
def norm(v):
 if not isinstance(v,list):return v
 out=[]
 for e in v:
  public=e.get('publicId',e.get('public_id'));origin=e.get('originNodeId',e.get('origin_node_id'));target=e.get('targetNodeId',e.get('target_node_id'))
  if not public or (origin is not None and (e.get('phase')!='bubble' or origin==target)):continue
  out.append({k:v for k,v in e.items() if k not in ('targetNodeId','target_node_id','originNodeId','origin_node_id')})
 return out
rows=[(apps.index(t['name']),norm(t['trace'])) for t in trace if t['phase']!='boot']
assert len(rows)==128
(d/'fixtures/trace.json').write_text(json.dumps(rows,ensure_ascii=False,separators=(',',':')))
expected=json.loads((d/'results/replay-samara.json').read_text())['summary']['semantic']
(d/'fixtures/expected.json').write_text(json.dumps(expected,ensure_ascii=False,separators=(',',':')))
f=gzip.compress((d/'build/samara-wasi.wasm').read_bytes(),mtime=0)
b=base64.b64encode(f).decode()
for i in range(0,len(b),48000):(d/'fixtures'/f'guest-{i//48000:02}.b64').write_text(b[i:i+48000])
print('guest',hashlib.sha256((d/'build/samara-wasi.wasm').read_bytes()).hexdigest(),'trace',len(rows))
