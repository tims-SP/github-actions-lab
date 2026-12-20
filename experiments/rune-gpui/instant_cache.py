"""Matched cached GPUI entity / Rune embed primitive benchmark. No renderer changes."""
import os, shutil, statistics, subprocess, sys, time
import run as base

def build(engine):
    pin=base.PINS[engine]
    source=base.WORK/engine
    fixture=base.WORK/(engine+"-fixture")
    source.mkdir(exist_ok=True);(fixture/"src").mkdir(parents=True,exist_ok=True)
    log=engine+"-build.log"
    for cmd in (["git","init"],["git","fetch","--depth=1",pin["repo"],pin["sha"]],["git","checkout","--detach","FETCH_HEAD"]):
        base.command(cmd,source,log)
    assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=source,text=True).strip()==pin["sha"]
    dep='gpui={path="../gpui/crates/gpui",default-features=false,features=["test-support"]}' if engine=="gpui" else 'rune={path="../rune/crates/rune",default-features=false,features=["full-runtime","text-full","retained-paint"]}\nrune-embed={path="../rune/crates/rune-embed"}'
    (fixture/"Cargo.toml").write_text('[package]\nname="paired-'+engine+'"\nversion="0.1.0"\nedition="2024"\n[dependencies]\n'+dep+'\n'+base.PROFILE,encoding="utf-8")
    shutil.copyfile(base.HERE/("rune_cached_instant.rs" if engine=="rune" else "gpui_cached.rs"),fixture/"src/main.rs")
    shutil.copyfile(source/"Cargo.lock",fixture/"Cargo.lock")
    t=time.monotonic()
    base.command(["cargo","+"+base.PINS["rust"],"build","--release","-j","2"],fixture,log)
    shutil.copyfile(fixture/"Cargo.lock",base.OUT/(engine+"-Cargo.lock"))
    exe=fixture/"target/release"/("paired-"+engine+(".exe" if os.name=="nt" else ""))
    assert exe.is_file()
    return exe,{"status":"built","build_s":time.monotonic()-t,"binary_bytes":exe.stat().st_size}

def main():
    base.write("environment.json",{"platform":base.platform.platform(),"machine":base.platform.machine(),"cpu_count":os.cpu_count(),"pins":base.PINS,"lab_sha":os.getenv("GITHUB_SHA"),"scope":"CPU-only public cached GPUI vs Rune public EmbedState::apply_ops in Runtime::update_if with Tx::instant; Rune every-frame geometry/color and GPUI fixture checks outside timing; default convenience API remains failed separately; no pixel parity or hardware claims"})
    bins={};status={};samples=[];pairs=[]
    for e in base.ENGINES:
        try:bins[e],status[e]=build(e)
        except Exception as exc:status[e]={"status":"failed","error":repr(exc)}
    base.write("build.json",status)
    if len(bins)!=2:return 1
    for n in (1000,10000,100000):
        for mode in ("single","1","5","10","25","50","all"):
            for rep in range(3 if n<100000 else 1):
                pair={}
                for e in (base.ENGINES if rep%2==0 else base.ENGINES[::-1]):
                    try:
                        row=base.execute(bins[e],e,n,mode,rep,21 if n<100000 else 3)
                        row["correctness"]="passed_fixture_geometry_color_assertions"
                    except Exception as exc:row={"status":"failed","engine":e,"n":n,"mode":mode,"repetition":rep,"error":repr(exc)}
                    samples.append(row);pair[e]=row
                    base.write("samples.json",samples)
                a,b=(pair[e] for e in base.ENGINES)
                out={"n":n,"mode":mode,"repetition":rep,"gpui":a["status"],"rune":b["status"],"status":"failed"}
                if a["status"]==b["status"]=="pass":
                    x,y=statistics.median(a["frames_ms"]),statistics.median(b["frames_ms"])
                    out.update(status="pass",gpui_p50_ms=x,rune_p50_ms=y,rune_over_gpui=y/x if x else None)
                pairs.append(out);base.write("pairs.json",pairs)
                # Stop this platform on a systematic correctness failure; don't burn CI on invalid geometry.
                if n==1000 and mode=="single" and rep==0 and out["status"]!="pass":return 1
    return int(any(p["status"]!="pass" for p in pairs))
if __name__=="__main__":sys.exit(main())
