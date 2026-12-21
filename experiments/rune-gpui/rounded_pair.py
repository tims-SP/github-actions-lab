"""Matched circular rounded rectangles and 4px inside borders, with independent SDF oracle."""
import json,os,sys,subprocess,time,statistics,pathlib,shutil,gzip,hashlib
import run as base
import math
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
    shutil.copyfile(base.HERE/("rounded_"+e+".rs"),fx/"src/main.rs")
    shutil.copyfile(src/"Cargo.lock",fx/"Cargo.lock")
    t=time.monotonic()
    base.command(["cargo","+"+base.PINS["rust"],"build","--release","-j","2"],fx,log)
    shutil.copyfile(fx/"Cargo.lock",OUT/(e+"-gpu-Cargo.lock"))
    return fx/"target/release"/("gpu-"+e), time.monotonic()-t

def validate_pixels(raw,n,mode,frame):
    c=int(n**.5);cell=512//c;w=cell-2;radius=6
    assert len(raw)==512*512*4
    mismatch=0;max_delta=0;first=None;checked=0;edge=0
    classes={"background":0,"fill":0,"border":0}
    # Circular rounded-box signed distance at pixel centers. Inset 4px
    # preserves the center of each corner circle; inner boundary is d=-4.
    for y in range(512):
        for x in range(512):
            col=x//cell;row=y//cell
            qx=abs(x%cell+0.5-w/2)-(w/2-radius)
            qy=abs(y%cell+0.5-w/2)-(w/2-radius)
            d=math.hypot(max(qx,0),max(qy,0))+min(max(qx,qy),0)-radius
            if abs(d)<=1.0 or (mode=="round-border" and abs(d+4)<=1.0):
                edge+=1
                continue
            if d>0:
                kind="background";want=[0,0,0,255]
            elif mode=="round-border" and d>-4:
                kind="border";want=[0,255,0,255]
            else:
                kind="fill"
                want=[255,0,0,255] if (row*c+col+frame)%2==0 else [0,0,255,255]
            checked+=1;classes[kind]+=1
            i=(y*512+x)*4
            delta=max(abs(raw[i+k]-want[k]) for k in range(4))
            max_delta=max(max_delta,delta)
            if delta>4:
                mismatch+=1
                if first is None:first={"x":x,"y":y,"actual":list(raw[i:i+4]),"expected":want,"signed_distance":d}
    assert checked+edge==512*512 and classes["background"]>0 and classes["fill"]>0
    assert mode!="round-border" or classes["border"]>0
    return {"mismatch_pixels":mismatch,"max_channel_delta":max_delta,"first_mismatch":first,"checked_pixels":checked,"excluded_aa_pixels":edge,"checked_classes":classes}

def one(exe,e,n,mode,rep,runs):
    stem=f"{e}-{n}-{mode}-{rep}"
    raw=OUT/(stem+".rgba")
    started=time.monotonic()
    with (OUT/(stem+".jsonl")).open("w") as f,(OUT/(stem+".stderr")).open("w") as log:
        subprocess.run([str(exe),str(n),mode,str(runs),str(raw)],stdout=f,stderr=log,check=True,timeout=600)
    data=[json.loads(l) for l in (OUT/(stem+".jsonl")).read_text().splitlines() if l.startswith("{")]
    assert len(data)==runs
    pixels=raw.read_bytes()
    oracle=validate_pixels(pixels,n,mode,runs+2)
    return dict(engine=e,n=n,mode=mode,rep=rep,status="pass" if oracle["mismatch_pixels"]==0 else "oracle_mismatch",oracle=oracle,raw=raw.name,sha256=hashlib.sha256(pixels).hexdigest(),samples=data,
                build_p50_ms=statistics.median(x["build_ms"] for x in data),
                render_readback_p50_ms=statistics.median(x["render_readback_ms"] for x in data),
                total_p50_ms=statistics.median(x["build_ms"]+x["render_readback_ms"] for x in data),
                wall_s=time.monotonic()-started)

def main():
    base.write("environment.json",{"pins":base.PINS,"scope":"Linux hosted runner, offscreen GPU API with synchronous readback. Software Vulkan forced by ICD. Effects: 6px circular rounded rectangles, optional 4px opaque inside border. Independent pixel-center SDF oracle, tolerance 4/255 outside a 1px AA band around both boundaries. Full raw images and full pair difference retained; AA-band exact equivalence not required. No claim for blur, rounded clipping, transform, arbitrary blend modes, physical GPU or scanout.","lab_sha":os.getenv("GITHUB_SHA"),"icd":os.getenv("VK_ICD_FILENAMES"),"runner":base.platform.platform(),"cpu":os.cpu_count()})
    bins={};builds={}
    for e in base.ENGINES:
        try:
            bins[e],seconds=build(e);builds[e]={"status":"built","seconds":seconds}
        except Exception as exc:builds[e]={"status":"failed","error":repr(exc)}
        base.write("build.json",builds)
    rows=[];pairs=[]
    for n in (64,256,1024):
        for mode in ("round","round-border"):
            for rep in range(3):
                by={}
                for e in (base.ENGINES if rep%2==0 else base.ENGINES[::-1]):
                    try:row=one(bins[e],e,n,mode,rep,21)
                    except Exception as exc:row=dict(engine=e,n=n,mode=mode,rep=rep,status="failed",error=repr(exc))
                    by[e]=row;rows.append(row);base.write("samples.json",rows)
                a,b=(by[e] for e in base.ENGINES)
                p={"n":n,"mode":mode,"rep":rep,"gpui":a["status"],"rune":b["status"],"status":"failed"}
                if "raw" in a and "raw" in b:
                    x=(OUT/a["raw"]).read_bytes();y=(OUT/b["raw"]).read_bytes()
                    diff=sum(any(abs(x[i+k]-y[i+k])>4 for k in range(4)) for i in range(0,len(x),4))
                    p.update(status="pass" if a["status"]==b["status"]=="pass" else "oracle_mismatch",pixel_diff_fraction=diff/(512*512),gpui_ms=a["total_p50_ms"],rune_ms=b["total_p50_ms"],gpui_oracle=a["oracle"],rune_oracle=b["oracle"])
                    # Full-image differences are diagnostic; boundary AA conventions may differ.
                    p["comparison_scope"]="independent non-edge oracle; full difference diagnostic only"
                pairs.append(p);base.write("pairs.json",pairs)
    for raw in OUT.glob("*.rgba"):
        compressed=raw.with_suffix(".rgba.gz")
        compressed.write_bytes(gzip.compress(raw.read_bytes(),mtime=0))
        raw.unlink()
    for row in rows:
        if "raw" in row:row["raw"]+=".gz"
    base.write("samples.json",rows)
    return int(not pairs or any(p["status"]!="pass" for p in pairs))
if __name__=="__main__":sys.exit(main())
