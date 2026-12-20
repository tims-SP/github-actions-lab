"""Q10: independent offscreen render targets, interleaved draw order, resize/recreate, all-frame pixel checks. Not native windows."""
import json,os,sys,subprocess,time,statistics,shutil,gzip,hashlib
import run as base
OUT=base.OUT
def build(e):
    src=base.WORK/e
    fx=base.WORK/("gpu-"+e)
    src.mkdir(exist_ok=True);(fx/"src").mkdir(parents=True,exist_ok=True)
    p=base.PINS[e]
    log=e+"-gpu-build.log"
    for cmd in (["git","init"],["git","fetch","--depth=1",p["repo"],p["sha"]],["git","checkout","--detach","FETCH_HEAD"]):
        base.command(cmd,src,log)
    assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=src,text=True).strip()==p["sha"]
    dep=('gpui={path="../gpui/crates/gpui",default-features=false,features=["bench-support"]}\ngpui_wgpu={path="../gpui/crates/gpui_wgpu",features=["bench-support"]}\nenv_logger="0.11"\n' if e=="gpui" else 'rune={path="../rune/crates/rune",default-features=false,features=["headless","text-full","wgsl-compiler","retained-paint"]}\nbytemuck="1"\n')
    (fx/"Cargo.toml").write_text('[package]\nname="gpu-'+e+'"\nversion="0.1.0"\nedition="2024"\n[dependencies]\n'+dep+base.PROFILE)
    shutil.copyfile(base.HERE/("targets_"+e+".rs"),fx/"src/main.rs")
    shutil.copyfile(src/"Cargo.lock",fx/"Cargo.lock")
    t=time.monotonic()
    base.command(["cargo","+"+base.PINS["rust"],"build","--release","-j","2"],fx,log)
    shutil.copyfile(fx/"Cargo.lock",OUT/(e+"-gpu-Cargo.lock"))
    return fx/"target/release"/("gpu-"+e), time.monotonic()-t


def verify(raw,slot,mode,f):
    d=256 if mode=="churn" and slot==0 and f>=12 else 128+32*(slot%3)
    assert len(raw)==d*d*4
    c=d//8
    expected=bytearray(bytes([0,0,0,255])*(d*d))
    for ty in range(8):
        for tx in range(8):
            color=bytes([255,0,0,255] if (tx+ty+slot+f)%2==0 else [0,0,255,255])
            for y in range(ty*c+1+slot//4,ty*c+1+slot//4+c-8):
                x=tx*c+1+slot%4
                i=(y*d+x)*4
                expected[i:i+4*(c-8)]=color*(c-8)
    delta=max(abs(a-b) for a,b in zip(raw,expected))
    assert delta<=4,(slot,mode,delta)
    return delta

def one(exe,e,n,mode,rep,runs):
    stem=f"{e}-{n}-{mode}-{rep}"
    with (OUT/(stem+".jsonl")).open("w") as f,(OUT/(stem+".stderr")).open("w") as log:
        subprocess.run([str(exe),str(n),mode,str(runs),str(OUT/stem)],stdout=f,stderr=log,check=True,timeout=600)
    data=[json.loads(l) for l in (OUT/(stem+".jsonl")).read_text().splitlines() if l.startswith("{")]
    assert len(data)==runs and all(x["validated_targets"]==n for x in data)
    assert [x["frame"] for x in data]==list(range(3,runs+3))
    outputs=[]
    for i in range(n):
        f=OUT/f"{stem}-{i}.rgba"
        raw=f.read_bytes();delta=verify(raw,i,mode,runs+2)
        outputs.append(dict(slot=i,raw=f.name+".gz",sha256=hashlib.sha256(raw).hexdigest(),oracle_delta=delta))
    frames=[x["build_ms"]+x["render_readback_ms"]+x["recreate_ms"] for x in data]
    return dict(engine=e,n=n,mode=mode,rep=rep,status="pass",outputs=outputs,validated_measured_targets=n*runs,samples=data,
        batch_p50_ms=statistics.median(frames),batch_p95_ms=sorted(frames)[int((len(frames)-1)*.95)],lifecycle_events=[x for x in data if x["frame"] in (8,12)] if mode=="churn" else [])

def main():
    base.write("environment.json",{"pins":base.PINS,"lab_sha":os.getenv("GITHUB_SHA"),"icd":os.getenv("VK_ICD_FILENAMES"),"scope":"Linux software Vulkan; 2/4/8 independent offscreen targets, 64 rectangles each, interleaved order, resize slot 0 and recreate slot 1 in churn; full pixel assertion on every rendered target including warmup; independent final oracle and cross-engine parity. GPUI headless context shares device; Rune explicitly shares Gpu with independent renderer/atlas/target. No native windows, cross-app composition or hardware GPU claim. Timings include readback, exclude oracle and file IO."})
    bins={};builds={}
    for e in base.ENGINES:
        try:
            bins[e],seconds=build(e);builds[e]={"status":"built","seconds":seconds}
        except Exception as exc:builds[e]={"status":"failed","error":repr(exc)}
        base.write("build.json",builds)
    rows=[];pairs=[]
    for n in (2,4,8):
        for mode in ("steady","churn"):
            for rep in range(3):
                by={}
                for e in (base.ENGINES if rep%2==0 else base.ENGINES[::-1]):
                    try:row=one(bins[e],e,n,mode,rep,21)
                    except Exception as exc:row=dict(engine=e,n=n,mode=mode,rep=rep,status="failed",error=repr(exc))
                    by[e]=row;rows.append(row);base.write("samples.json",rows)
                a,b=(by[e] for e in base.ENGINES)
                p=dict(n=n,mode=mode,rep=rep,gpui=a["status"],rune=b["status"],status="failed")
                if a["status"]==b["status"]=="pass":
                    deltas=[]
                    for x,y in zip(a["outputs"],b["outputs"]):
                        u=(OUT/x["raw"].removesuffix(".gz")).read_bytes();v=(OUT/y["raw"].removesuffix(".gz")).read_bytes()
                        assert len(u)==len(v)
                        deltas.append(max(abs(i-j) for i,j in zip(u,v)))
                    p.update(status="pass" if max(deltas)<=4 else "pair_mismatch",max_channel_delta=max(deltas),gpui_ms=a["batch_p50_ms"],rune_ms=b["batch_p50_ms"])
                pairs.append(p);base.write("pairs.json",pairs)
    for raw in OUT.glob("*.rgba"):
        raw.with_suffix(".rgba.gz").write_bytes(gzip.compress(raw.read_bytes(),mtime=0));raw.unlink()
    return int(not pairs or any(p["status"]!="pass" for p in pairs))
if __name__=="__main__":sys.exit(main())
