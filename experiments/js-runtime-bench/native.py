#!/usr/bin/env python3
"""First-stage native benchmark; raw measurements, not a six-platform ranking."""
import os, sys, pathlib, subprocess, time, json, csv, hashlib, random, statistics, threading, signal, re, shutil, platform, gzip
ROOT=pathlib.Path.cwd()
OUT=ROOT/"results"; OUT.mkdir(exist_ok=True)
WORK=ROOT/"runtime-work"; WORK.mkdir(exist_ok=True)
LOG=OUT/"logs"; LOG.mkdir(exist_ok=True)
def write(name,obj): (OUT/name).write_text(json.dumps(obj,indent=2,ensure_ascii=False))
def sha(p):
    with open(p,"rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def emit(name,obj):
    with (OUT/name).open("a") as f: f.write(json.dumps(obj,ensure_ascii=False)+"\n")
def setup(tag,cmd,timeout=2400):
    with (LOG/(tag+".log")).open("w") as f:
        f.write(repr(cmd)+"\n"); f.flush()
        try:
            r=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,timeout=timeout,check=False)
            rc=r.returncode
        except Exception as e:
            f.write(repr(e)); rc=-1
    emit("setup.jsonl",dict(name=tag,command=cmd,exit_code=rc))
    return rc==0
def clone(name,url,commit):
    p=WORK/name
    if not p.exists(): p.mkdir()
    if not setup(name+"-init",["git","-C",str(p),"init","-q"]): return None
    if not setup(name+"-fetch",["git","-C",str(p),"fetch","--depth=1",url,commit]): return None
    if not setup(name+"-checkout",["git","-C",str(p),"checkout","--detach","FETCH_HEAD"]): return None
    if subprocess.check_output(["git","-C",str(p),"rev-parse","HEAD"],text=True).strip()!=commit: return None
    return p
def sizes(label,kind,path):
    if not path.exists(): return
    if path.is_file():
        n=path.stat().st_size
        # gzip is measured only for individual artifacts, not entire distributions.
        gz=WORK/("measure-"+hashlib.sha256(str(path).encode()).hexdigest()[:12]+".gz")
        with path.open("rb") as src,gz.open("wb") as dst:
            with gzip.GzipFile(fileobj=dst,mode="wb",mtime=0,compresslevel=6) as z: shutil.copyfileobj(src,z)
        emit("sizes.jsonl",dict(label=label,kind=kind,path=str(path.relative_to(ROOT)),bytes=n,gzip6_bytes=gz.stat().st_size,sha256=sha(path)))
        gz.unlink()
    else:
        files=[p for p in path.rglob("*") if p.is_file() and not p.is_symlink()]
        emit("sizes.jsonl",dict(label=label,kind=kind,path=str(path.relative_to(ROOT)),bytes=sum(p.stat().st_size for p in files),file_count=len(files),scope="sum regular file lengths; excludes symlinks and filesystem allocation"))
versions={"node":"24.24.0","deno":"2.9.9","bun":"1.4.5","hermes":"563b73fc868409b3b59ca77278b9fad963e507aa","qjs":"d7215b0ad3fc2c562e8317fd9bca058fd4863804","octane":"570ad1ccfe86e3eecba0636c8f932ac08edec517"}
write("manifest.json",versions)
write("environment.json",dict(platform=platform.platform(),machine=platform.machine(),cpu_count=os.cpu_count(),affinity=sorted(os.sched_getaffinity(0)),github_run_id=os.environ.get("GITHUB_RUN_ID"),github_run_attempt=os.environ.get("GITHUB_RUN_ATTEMPT"),github_sha=os.environ.get("GITHUB_SHA"),cpuinfo=pathlib.Path("/proc/cpuinfo").read_text(),meminfo=pathlib.Path("/proc/meminfo").read_text(),runner_image=os.environ.get("ImageVersion"),affinity_mode="default multicore",clock="perf_counter_ns",warmup_workload="synthetic diagnostic, not standard suite"))
bins={}
for name,url,archive,extract,binary in [
 ("node","https://nodejs.org/dist/v"+versions["node"]+"/node-v"+versions["node"]+"-linux-x64.tar.xz","node.tar.xz",["tar","-xJf"],"node-v"+versions["node"]+"-linux-x64/bin/node"),
 ("deno","https://github.com/denoland/deno/releases/download/v"+versions["deno"]+"/deno-x86_64-unknown-linux-gnu.zip","deno.zip",["unzip","-oq"],"deno"),
 ("bun","https://github.com/oven-sh/bun/releases/download/bun-v"+versions["bun"]+"/bun-linux-x64.zip","bun.zip",["unzip","-oq"],"bun-linux-x64/bun")]:
    arc=WORK/archive; dest=WORK/(name+"-dist"); dest.mkdir(exist_ok=True)
    if not setup(name+"-download",["curl","-fL","--retry","3","--max-time","180",url,"-o",str(arc)],240): continue
    sizes(name,"download_archive",arc)
    cmd=extract+[str(arc)]+(["-C",str(dest)] if name=="node" else ["-d",str(dest)])
    if setup(name+"-extract",cmd,180):
        sizes(name,"distribution_unpacked",dest)
        if (dest/binary).is_file(): bins[name]=dest/binary
q=clone("quickjs","https://github.com/quickjs-ng/quickjs.git",versions["qjs"])
if q and setup("qjs-config",["cmake","-S",str(q),"-B",str(q/"build"),"-G","Ninja","-DCMAKE_BUILD_TYPE=Release"]) and setup("qjs-build",["cmake","--build",str(q/"build"),"-j","2"]):
    if (q/"build/qjs").is_file(): bins["qjs"]=q/"build/qjs"
h=clone("hermes","https://github.com/facebook/hermes.git",versions["hermes"])
if h and setup("hermes-config",["cmake","-S",str(h),"-B",str(h/"build"),"-G","Ninja","-DCMAKE_BUILD_TYPE=Release","-DHERMES_ENABLE_DEBUGGER=OFF","-DHERMES_BUILD_SHARED_JSI=OFF","-DHERMES_ENABLE_JIT=OFF"]) and setup("hermes-build",["cmake","--build",str(h/"build"),"--target","hermes","hermesc","-j","2"],4200):
    if (h/"build/bin/hermes").is_file(): bins["hermes"]=h/"build/bin/hermes"
for name,b in bins.items():
    sizes(name,"runtime_binary",b)
    setup(name+"-version",[str(b),"--version"],15)
    setup(name+"-ldd",["ldd",str(b)],15)
    # Linked libraries are listed, not added to package size or double counted.
write("available.json",{n:str(p) for n,p in bins.items()})
if not bins: raise SystemExit("No runtime built or installed")
octane=clone("octane","https://github.com/chromium/octane.git",versions["octane"])
prefix="if(typeof print==='undefined') globalThis.print=function(x){console.log(x);};\n"
cases=WORK/"cases"; cases.mkdir(exist_ok=True)
def make(name,source):
    p=cases/(name+".js"); p.write_text(prefix+source); sizes(name,"source",p); return p
startup={}
startup["hello"]=make("hello","print('CHECK:42');\n")
for n in [10,100,1024]:
    src=""; i=0
    while len(src)<n*1024:
        src+="function f"+str(i)+"(x){return (x+"+str(i)+")|0;}\n"; i+=1
    startup["bundle_"+str(n)+"KiB"]=make("bundle_"+str(n)+"KiB",src+"print('CHECK:'+f0(42));\n")
# Fixed, deterministic work per operation. Every window includes time from prior end.
warm=make("warmup",r"""
function work(){var s=0;for(var j=0;j<2048;j++) s=(s+((j*13)^7))|0;return s}
var expected=work(); // correctness precheck; excluded from timing, one invocation disclosed
var start=Date.now(), last=start, count=0, all=0;
while(Date.now()-start<10000){
    if(work()!==expected)throw Error("checksum");count++;all++;
    var now=Date.now();
    if(now-last>=100){print('WINDOW:'+JSON.stringify({start_ms:last-start,end_ms:now-start,operations:count}));last=now;count=0;}
}
print('CHECK:'+expected); print('TOTAL:'+all);
""")
# Independently compute expected value, avoid comparing only self-generated checks.
warm_check=sum((j*13)^7 for j in range(2048))
oct=None
if octane:
    run=(octane/"run.js").read_text()
    names=re.findall(r"load\(base_dir \+ '([^']+)'\);",run)
    if len(names)>10:
        # One concatenated script adapter for non-shell runtimes; original benchmark
        # sources and score algorithm unchanged. Label as adapted, not official browser score.
        oct=make("octane2_adapted","\n".join((octane/n).read_text() for n in names)+"\n"+re.sub(r"load\(base_dir \+ '[^']+'\);","",run))
variants={}
for n,b in bins.items():
    b=str(b)
    base=[b,"run","--no-check"] if n=="deno" else [b]
    variants[n+"_source"]=(base,{})
    if n=="node": variants[n+"_jitless"]=([b,"--jitless"],{})
    if n=="deno": variants[n+"_jitless"]=([b,"run","--no-check","--v8-flags=--jitless"],{})
    if n=="bun": variants[n+"_jitless"]=([b],{"BUN_JSC_useJIT":"0"})
# Command construction for cache pairs; identical vm loader and flags for both.
node_loader=WORK/"node-loader.cjs"
node_loader.write_text("""
const fs=require('node:fs'),vm=require('node:vm');
const [mode,source,cache]=process.argv.slice(2);
const code=fs.readFileSync(source,'utf8');
const opts=mode==='cached'?{cachedData:fs.readFileSync(cache)}:{};
const s=new vm.Script(code,opts);
if(mode==='compile'){fs.writeFileSync(cache,s.createCachedData());console.log('CACHE_CREATED');}
else {if(mode==='cached'&&s.cachedDataRejected!==false)throw Error('cache rejected');s.runInThisContext();}
""")
compiled={}
counter=0
def measure(variant,case,rep,cmd,extra_env=None,kind="timing",timeout=240):
    global counter
    counter+=1
    name=f"{counter:05d}-{variant}-{case}-{rep}-{kind}"
    stdout=LOG/(name+".stdout"); stderr=LOG/(name+".stderr")
    env=os.environ.copy()
    env.update(extra_env or {})
    # Isolate Deno's source-mode on-disk cache by sample. Any cached mode must
    # explicitly use a persistent location in later experiments.
    if variant.startswith("deno") and "DENO_DIR" not in (extra_env or {}):
        env["DENO_DIR"]=str(WORK/"deno-sample-cache"/name)
    cmd=list(map(str,cmd))
    pid=None; rc=-1; usage=None; samples=[]; stop=threading.Event()
    begin=time.perf_counter_ns()
    try:
        with stdout.open("wb") as out,stderr.open("wb") as err:
            actions=[(os.POSIX_SPAWN_DUP2,out.fileno(),1),(os.POSIX_SPAWN_DUP2,err.fileno(),2)]
            pid=os.posix_spawn(cmd[0],cmd,env,file_actions=actions,setpgroup=0)
            def kill():
                try: os.killpg(pid,signal.SIGKILL)
                except ProcessLookupError: pass
            def sample():
                while not stop.is_set():
                    try:
                        status=pathlib.Path(f"/proc/{pid}/status").read_text()
                        d={k:int(v) for k,v in re.findall(r"^(VmRSS|VmHWM|VmSize):\s+(\d+)",status,re.M)}
                        try:
                            roll=pathlib.Path(f"/proc/{pid}/smaps_rollup").read_text()
                            d.update({k:int(v) for k,v in re.findall(r"^(Pss|Private_Clean|Private_Dirty):\s+(\d+)",roll,re.M)})
                        except OSError: pass
                        stat=pathlib.Path(f"/proc/{pid}/stat").read_text().rsplit(")",1)[1].split()
                        d.update(user_ticks=int(stat[11]),system_ticks=int(stat[12]))
                        samples.append(dict(elapsed_ms=(time.perf_counter_ns()-begin)/1e6,**d))
                    except (OSError,IndexError,ValueError): pass
                    stop.wait(.1)
            sampler=None
            if kind=="profile":
                sampler=threading.Thread(target=sample,daemon=True); sampler.start()
            timer=threading.Timer(timeout,kill); timer.daemon=True; timer.start()
            try:
                _,status,usage=os.wait4(pid,0); rc=os.waitstatus_to_exitcode(status)
                elapsed=(time.perf_counter_ns()-begin)/1e6
            finally:
                timer.cancel(); stop.set()
                if sampler: sampler.join(timeout=2)
    except Exception as e:
        elapsed=(time.perf_counter_ns()-begin)/1e6
        stderr.write_text(repr(e))
    output=stdout.read_text(errors="replace") if stdout.exists() else ""
    check=None
    if kind=="compile": check=rc==0 and "CHECK:" not in output
    elif case.startswith("octane"):
        check=rc==0 and bool(re.search(r"Score \(version [^)]+\):\s*[\d.]+",output))
    else:
        expected=warm_check if case=="warmup" else 42
        check=rc==0 and ("CHECK:"+str(expected)) in output.splitlines()
    row=dict(id=name,variant=variant,case=case,rep=rep,kind=kind,command=cmd,env=extra_env or {},wall_ms=elapsed,exit_code=rc,correct=check,stdout=str(stdout.relative_to(OUT)),stderr=str(stderr.relative_to(OUT)))
    if usage:
        row.update(user_cpu_ms=usage.ru_utime*1000,system_cpu_ms=usage.ru_stime*1000,peak_rss_kib_wait4=usage.ru_maxrss,minor_faults=usage.ru_minflt,major_faults=usage.ru_majflt,voluntary_switches=usage.ru_nvcsw,involuntary_switches=usage.ru_nivcsw)
    if samples:
        for s in samples: emit("resources.jsonl",dict(id=name,variant=variant,case=case,**s))
        row["sampled_peak_rss_kib"]=max(s.get("VmHWM",0) for s in samples)
    for l in output.splitlines():
        if l.startswith("WINDOW:"):
            try: emit("timeseries.jsonl",dict(id=name,variant=variant,rep=rep,kind=kind,**json.loads(l[7:])))
            except ValueError: pass
        if case.startswith("octane") and re.match(r"^[\w ()-]+: [\d.]+$",l):
            k,v=l.rsplit(": ",1); emit("octane_scores.jsonl",dict(id=name,variant=variant,name=k,score=float(v),valid=check))
    emit("samples.jsonl",row)
    if variant.startswith("deno"):
        shutil.rmtree(WORK/"deno-sample-cache"/name,ignore_errors=True)
    return row
# A practical first batch: isolated process startup (30 repeats); 10 independent
# warmup curves; 3 complete Octane executions. No claims of P99 or hardware energy.
allcases=dict(startup,warmup=warm)
if oct: allcases["octane2_adapted"]=oct
for n,b in bins.items():
    for case,p in allcases.items():
        if n=="node":
            for jitless in (False,True):
                flags=["--no-lazy"]+(["--jitless"] if jitless else [])
                tag="node_eager"+("_jitless" if jitless else "")
                cache=WORK/(tag+"-"+case+".cache")
                r=measure(tag,case,0,[b,*flags,node_loader,"compile",p,cache],kind="compile")
                if r["correct"] and cache.exists():
                    sizes(tag+"-"+case,"code_cache",cache)
                    compiled[(tag+"_cached",case)]=([b,*flags,node_loader,"cached",p,cache],{})
                    compiled[(tag+"_source",case)]=([b,*flags,node_loader,"source",p,cache],{})
        if n=="hermes":
            compiler=b.parent/"hermesc"
            if compiler.exists():
                artifact=WORK/(case+".hbc")
                r=measure("hermes_hbc",case,0,[compiler,"-O","-emit-binary","-out",artifact,p],kind="compile")
                if r["correct"] and artifact.exists():
                    sizes("hermes-"+case,"bytecode",artifact)
                    compiled[("hermes_hbc",case)]=([b,"-b",artifact],{})
        if n=="bun":
            artifact=WORK/("bun-"+case)
            r=measure("bun_standalone_bytecode",case,0,[b,"build","--compile","--bytecode","--outfile",artifact,p],kind="compile")
            if r["correct"] and artifact.exists():
                sizes("bun-"+case,"standalone_executable_includes_runtime",artifact)
                compiled[("bun_standalone_bytecode",case)]=([artifact],{})
                compiled[("bun_standalone_bytecode_jitless",case)]=([artifact],{"BUN_JSC_useJIT":"0"})
        if n=="qjs":
            artifact=WORK/("qjs-"+case)
            r=measure("qjs_standalone",case,0,[b,"-c",p,"-o",artifact,"--exe",b],kind="compile")
            if r["correct"] and artifact.exists():
                sizes("qjs-"+case,"standalone_executable_includes_runtime",artifact)
                compiled[("qjs_standalone",case)]=([artifact],{})
rng=random.Random(421)
for case,p in allcases.items():
    group=[(name,cmd+[str(p)],env) for name,(cmd,env) in variants.items()]
    group.extend((name,cmd,env) for (name,k),(cmd,env) in compiled.items() if k==case)
    # Octane can be slow or unsupported in an interpreter; cap each run.
    reps=30 if case in startup else (10 if case=="warmup" else 3)
    for rep in range(1,reps+1):
        rng.shuffle(group)
        for name,cmd,env in group:
            print(case,rep,name,flush=True)
            measure(name,case,rep,cmd,env,timeout=180 if case.startswith("octane") else 90)
    if case in ("warmup","bundle_1024KiB"):
        for name,cmd,env in group: measure(name,case,1,cmd,env,kind="profile",timeout=90)
rows=[json.loads(s) for s in (OUT/"samples.jsonl").read_text().splitlines()]
fields=["id","variant","case","rep","kind","wall_ms","user_cpu_ms","system_cpu_ms","peak_rss_kib_wait4","sampled_peak_rss_kib","minor_faults","major_faults","voluntary_switches","involuntary_switches","exit_code","correct"]
with (OUT/"samples.csv").open("w") as f:
    w=csv.DictWriter(f,fieldnames=fields,extrasaction="ignore");w.writeheader();w.writerows(rows)
groups={}
for r in rows:
    if r["kind"]=="timing": groups.setdefault((r["variant"],r["case"]),[]).append(r)
summary=[]
for (variant,case),rs in sorted(groups.items()):
    ok=[r for r in rs if r["correct"]]
    d=dict(variant=variant,case=case,total=len(rs),valid=len(ok))
    for k in ("wall_ms","user_cpu_ms","system_cpu_ms","peak_rss_kib_wait4"):
        vals=[r[k] for r in ok if k in r]
        if vals: d[k]=dict(median=statistics.median(vals),min=min(vals),max=max(vals),stdev=statistics.stdev(vals) if len(vals)>1 else None)
    summary.append(d)
write("summary.json",summary)
write("coverage.json",dict(requested=list(versions),available=list(bins),jitless="requested flags only; independent tier verification pending",octane="adapted shell; scores valid only with successful completion",disk_cache="not forced cold",resource_scope="direct process, not process tree; sampled profile separate",unsupported_or_failed=[r for r in rows if not r["correct"]],not_attempted=["JetStream 3","Test262","WASM runtimes","Deno persistent cache","Snapshot","PGO","native AOT","multi-instance","GC and JIT traces","physical energy","other platforms","independent runner replication","confidence intervals"]))
print("Results:",len(rows),"records",sum(bool(r["correct"]) for r in rows),"valid")
if not all(any(r["variant"]==n+"_source" and r["case"]=="hello" and r["correct"] for r in rows) for n in ("node","deno","bun","qjs","hermes")):
    raise SystemExit("At least one required native engine failed; see artifacts")
