import pathlib,json,sys,statistics,re
d=pathlib.Path(__file__).resolve().parent.parent
apps=['feed-reader','staging-board','file-manager']
rows=json.loads((d/'fixtures/trace.json').read_text(encoding="utf-8"))
exp=json.loads((d/'fixtures/expected.json').read_text(encoding="utf-8"))
out=pathlib.Path(sys.argv[1])
results={}
for name in ('wasmtime','wamr','wasm2c'):
 p=out/(name+'.log')
 if not p.exists():continue
 rec=[];bench={};start={};checks={a:[] for a in apps};ops=[0]*3;motion=[0]*3;error=[]
 for line in p.read_text(encoding='utf-8',errors='strict').splitlines():
  line=line.strip()
  if line.startswith('APP_RESULT '):
   _,i,j,v=line.split(' ',3);i=int(i);j=int(j)
   v=json.loads(v);rec.append({'app':i,'seq':j,'value':v})
   if 'error' in v:error.append(v)
   ops[i]+=sum(len(b) for b in v.get('batches',[]));motion[i]+=sum(x[0]=='motion' for b in v.get('batches',[]) for x in b)
   if j>=0 and isinstance(rows[j][1],dict) and rows[j][1].get('message',{}).get('type')=='drain':
    checks[apps[i]].append(json.loads(v['reply'] or 'null'))
  elif line.startswith('APP_START '):start={k:float(v) for k,v in (s.split('=') for s in line.split()[1:])}
  elif line.startswith('APP_ROUND '):
   _,r,i,*kv=line.split();bench.setdefault(int(i),[]).append({k:float(v) for k,v in (s.split('=') for s in kv)})
 match={a:checks[a]==exp[a]['replies'] for a in apps};ok=len(rec)==131 and not error and all(match.values()) and len(bench)==3 and all(len(v)==8 for v in bench.values()) and motion==[exp[a]['motion'] for a in apps]
 summary={'pass':ok,'replies_match':match,'records':len(rec),'scene_ops':ops,'motion':motion,'start':start,'apps':{apps[i]:{k:statistics.median(r[k] for r in vs[1:]) for k in vs[0]} for i,vs in bench.items()},'error':error}
 (out/(name+'.json')).write_text(json.dumps(rec,ensure_ascii=False),encoding="utf-8")
 results[name]=summary
 print('APP_VERIFICATION',name,json.dumps(summary),flush=True)
(out/'summary.json').write_text(json.dumps(results,indent=2))
