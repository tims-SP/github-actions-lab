"""Fixed-height virtualized jump-to-settled CPU draw-list comparison."""
import json,os,shutil,statistics,subprocess,sys,time,psutil
import run as base
OUT=base.OUT

def build(e):
    src=base.WORK/e;fx=base.WORK/("list-"+e)
    src.mkdir(exist_ok=True);(fx/"src").mkdir(parents=True,exist_ok=True)
    p=base.PINS[e];log=e+"-list-build.log"
    for cmd in (["git","init"],["git","fetch","--depth=1",p["repo"],p["sha"]],["git","checkout","--detach","FETCH_HEAD"]):base.command(cmd,src,log)
    assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=src,text=True).strip()==p["sha"]
    dep=('gpui={path="../gpui/crates/gpui",default-features=false,features=["test-support"]}\n' if e=="gpui" else 'rune={path="../rune/crates/rune",default-features=false,features=["full-runtime","text-full","retained-paint","virtual-list"]}\n')
    (fx/"Cargo.toml").write_text('[package]\nname="list-'+e+'"\nversion="0.1.0"\nedition="2024"\n[dependencies]\n'+dep+base.PROFILE)
    shutil.copyfile(base.HERE/("list_"+e+".rs"),fx/"src/main.rs")
    shutil.copyfile(src/"Cargo.lock",fx/"Cargo.lock")
    t=time.monotonic()
    base.command(["cargo","+"+base.PINS["rust"],"build","--release","-j","2"],fx,log)
    shutil.copyfile(fx/"Cargo.lock",OUT/(e+"-list-Cargo.lock"))
    return fx/"target/release"/("list-"+e),time.monotonic()-t

def sample(exe,e,n,rep):
    stem=f"{e}-{n}-{rep}"
    start=time.monotonic();rss=0
    with (OUT/(stem+".jsonl")).open("w") as out,(OUT/(stem+".stderr")).open("w") as err:
        p=psutil.Popen([str(exe),str(n),"21"],stdout=out,stderr=err)
        while p.poll() is None:
            try:rss=max(rss,p.memory_info().rss)
            except (psutil.NoSuchProcess,psutil.AccessDenied):pass
            if time.monotonic()-start>180:p.kill();p.wait();raise TimeoutError("list jump timeout")
            time.sleep(.005)
        if p.returncode:raise RuntimeError(f"exit {p.returncode}")
    data=[json.loads(l) for l in (OUT/(stem+".jsonl")).read_text().splitlines() if l.startswith("{")]
    jumps=[x for x in data if "jump_ms" in x];init=[x for x in data if "init_ms" in x]
    assert len(jumps)==21 and len(init)==1 and init[0]["rows"]==n
    assert [x["top"] for x in jumps]==[(i*7919+37)%(n-19) for i in range(3,24)]
    return dict(engine=e,n=n,rep=rep,status="pass",jumps=jumps,init=init[0],p50_ms=statistics.median(x["jump_ms"] for x in jumps),max_builds=max(x["row_builds"] for x in jumps),peak_rss=rss or None)
def main():
    base.write("environment.json",{"pins":base.PINS,"lab_sha":os.getenv("GITHUB_SHA"),"platform":base.platform.platform(),"scope":"320x400 headless viewport, uniform 20px rows, 21 deterministic jumps after warmup, request-to-settled CPU draw-list, visible geometry/color assertions. GPUI forced draw; Rune settles native runtime steps. No GPU/present, native scroll-input or variable-height claim."})
    bins={};builds={}
    for e in base.ENGINES:
        try:bins[e],t=build(e);builds[e]={"status":"built","seconds":t}
        except Exception as exc:builds[e]={"status":"failed","error":repr(exc)}
        base.write("build.json",builds)
    rows=[];pairs=[]
    for n in (1000,10000,100000):
        for rep in range(3):
            by={}
            for e in (base.ENGINES if rep%2==0 else base.ENGINES[::-1]):
                try:row=sample(bins[e],e,n,rep)
                except Exception as exc:row=dict(engine=e,n=n,rep=rep,status="failed",error=repr(exc))
                rows.append(row);by[e]=row;base.write("samples.json",rows)
            a,b=(by[e] for e in base.ENGINES)
            p=dict(n=n,rep=rep,gpui=a["status"],rune=b["status"],status="failed")
            if a["status"]==b["status"]=="pass":p.update(status="pass",gpui_ms=a["p50_ms"],rune_ms=b["p50_ms"],gpui_max_builds=a["max_builds"],rune_max_builds=b["max_builds"])
            pairs.append(p);base.write("pairs.json",pairs)
    return int(any(x["status"]!="pass" for x in pairs))
if __name__=="__main__":sys.exit(main())
