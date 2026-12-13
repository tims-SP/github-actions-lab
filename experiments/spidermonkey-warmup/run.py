import sys, subprocess, pathlib, os, random, json, statistics, csv, time, resource
shell=os.path.abspath(sys.argv[1]); flavor=sys.argv[2]; out=pathlib.Path(sys.argv[3]);out.mkdir(parents=True,exist_ok=True)
script=os.path.abspath("experiments/spidermonkey-warmup/work.js")
help=subprocess.run([shell,"--help"],capture_output=True,text=True).stdout
(out/"shell-help.txt").write_text(help)
def probe(flags):
    p=subprocess.run([shell,*flags,"-e","print(JSON.stringify(typeof getJitCompilerOptions==='function'?getJitCompilerOptions():{}));"],capture_output=True,text=True,timeout=20)
    return dict(flags=flags,exit=p.returncode,out=p.stdout,err=p.stderr)
variants={"default":[],"interpreter":["--no-ion","--no-baseline","--no-blinterp","--no-native-regexp","--wasm-compiler=none"]}
if flavor=="pbl":
    variants={"pbl":["--portable-baseline"] if "--portable-baseline " in help else []}
    if "--portable-baseline" not in help: print("PBL build: verify compile configuration and shell runtime options",flush=True)
probes={k:probe(v) for k,v in variants.items()}
(out/"probes.json").write_text(json.dumps(probes,indent=2))
if any(v["exit"]!=0 for v in probes.values()):raise SystemExit("Required tier probe failed: "+str({k:(v["exit"],v["err"][:1000]) for k,v in probes.items()}))
if flavor=="native":
    opts=json.loads(probes["interpreter"]["out"])
    assert all(opts.get(k)==0 for k in ("ion.enable","baseline.enable","blinterp.enable")),opts
# independent Python oracle (same data contract, different implementation)
def expected(kind):
    rows=[((i*17+71)%10007,(i*31+71)%2048,i%3!=0) for i in range(512)]
    if kind=="scan":return sum(i+s for i,s,a in rows if a)
    if kind=="reduce":return sum(s+1 for i,s,a in rows if a)
    return sum(i+len("file"+str(i)) for i,s,a in rows if a and s>512)
rng=random.Random(741);rows=[]
# Each treatment fresh process; within process mock and real invoke same function.
treatments=[(0,"same","none"),(10,"same","none"),(100,"same","none"),(1000,"same","none"),(1000,"mismatch","none"),(0,"same","gc"),(1000,"same","gc")]
for rep in range(30):
    cells=[(v,k,*t) for v in variants for k in ("scan","reduce","filter") for t in treatments]
    rng.shuffle(cells)
    for v,k,w,shape,g in cells:
        t=time.perf_counter();p=subprocess.run([shell,*variants[v],script,str(k),str(w),shape,g],capture_output=True,text=True,timeout=40)
        if p.returncode:raise SystemExit(f"{v} {k} {w}: {p.stderr}")
        d=json.loads(p.stdout.strip().splitlines()[-1])
        if d["checksum"]!=expected(k):raise SystemExit("checksum mismatch: "+str(d))
        d.update(tier=v,rep=rep,wall_ms=(time.perf_counter()-t)*1000)
        rows.append(d)
        with (out/"samples.jsonl").open("a") as f:f.write(json.dumps(d)+"\n")
    print("completed rep",rep+1,"samples",len(rows),flush=True)
summary=[]
for v in variants:
 for k in ("scan","reduce","filter"):
  for w,shape,g in treatments:
   rs=[d for d in rows if (d["tier"],d["kind"],d["w"],d["shape"],d["gcMode"])==(v,k,w,shape,g)]
   base=[d for d in rows if (d["tier"],d["kind"],d["w"],d["shape"],d["gcMode"])==(v,k,0,"same",g)]
   d={"tier":v,"case":k,"warmup_calls":w,"shape":shape,"gc":g,"n":len(rs)}
   for metric in ("first_ms","first8_ms","first64_ms","warm_ms","gc_ms","hot_ms","wall_ms"):
    a=sorted(x[metric] for x in rs);m=statistics.median(a);d[metric+"_p50"]=m;d[metric+"_p95"]=a[28]
    if metric in ("first8_ms","first64_ms","hot_ms"):
     bm=statistics.median(x[metric] for x in base);d[metric+"_speedup"]=bm/m if m>0 else None
   d["warm_plus_first64_ms_p50"]=statistics.median(x["warm_ms"]+x["first64_ms"] for x in rs)
   summary.append(d)
with (out/"summary.csv").open("w") as f:
    writer=csv.DictWriter(f,fieldnames=list(summary[0]));writer.writeheader();writer.writerows(summary)
print("SUMMARY_BEGIN",flush=True)
for d in summary:
 print(json.dumps({k:v for k,v in d.items() if not k.endswith("_p95")}),flush=True)
print("SUMMARY_END",flush=True)
