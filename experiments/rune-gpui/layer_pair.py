"""Paired moving masks with two translucent layers, including alternating painter order; all timed frames checked."""
import json,os,sys,subprocess,time,statistics,pathlib,shutil,gzip,hashlib
import numpy as np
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
    shutil.copyfile(base.HERE/("layer_"+e+".rs"),fx/"src/main.rs")
    shutil.copyfile(src/"Cargo.lock",fx/"Cargo.lock")
    t=time.monotonic()
    base.command(["cargo","+"+base.PINS["rust"],"build","--release","-j","2"],fx,log)
    shutil.copyfile(fx/"Cargo.lock",OUT/(e+"-gpu-Cargo.lock"))
    return fx/"target/release"/("gpu-"+e), time.monotonic()-t

def expected(n,mode,frame):
    c=int(n**.5);cell=512//c;w=cell-2
    yy,xx=np.indices((512,512))
    lx=xx%cell;ly=yy%cell
    inside=(lx<w)&(ly<w)
    red=((yy//cell*c+xx//cell+frame)%2)==0
    shift=frame%2
    a=inside&(lx>=3+shift)&(lx<w-2+shift)&(ly>=2)&(ly<w-3)
    b=inside&(lx>=1)&(lx<w-4)&(ly>=4)&(ly<w-1)
    rgb=np.zeros((512,512,3),dtype=np.float64)
    rgb[:,:,0]=255*(inside&red);rgb[:,:,2]=255*(inside&~red)
    layers=((b,0.25,[255,255,255]),(a,0.5,[0,255,0])) if mode=="reverse-order" and frame%2 else ((a,0.5,[0,255,0]),(b,0.25,[255,255,255]))
    for mask,alpha,color in layers:
        rgb[mask]=np.rint(rgb[mask]*(1-alpha)+np.array(color)*alpha)
    want=np.empty((512,512,4),dtype=np.int16);want[:,:,:3]=rgb;want[:,:,3]=255
    classes={"background":int((~inside).sum()),"base":int((inside&~a&~b).sum()),"green_only":int((a&~b).sum()),"white_only":int((b&~a).sum()),"both":int((a&b).sum())}
    assert sum(classes.values())==512*512 and all(classes.values()),classes
    return want,classes

def validate_pixels(raw,n,mode,runs):
    assert len(raw)==runs*512*512*4
    frames=np.frombuffer(raw,dtype=np.uint8).reshape(runs,512,512,4)
    oracles=[expected(n,mode,f) for f in (0,1)]
    mismatch=0;max_delta=0;first=None;records=[]
    for i,actual in enumerate(frames):
        f=i+3;want,classes=oracles[f%2]
        delta=np.abs(actual.astype(np.int16)-want)
        bad=np.any(delta>4,axis=-1)
        count=int(bad.sum());mx=int(delta.max())
        mismatch+=count;max_delta=max(max_delta,mx)
        records.append({"frame":f,"mismatch_pixels":count,"max_channel_delta":mx,"checked_classes":classes})
        if count and first is None:
            y,x=map(int,np.argwhere(bad)[0])
            first={"frame":f,"x":x,"y":y,"actual":actual[y,x].tolist(),"expected":want[y,x].tolist()}
    return {"mismatch_pixels":mismatch,"max_channel_delta":max_delta,"first_mismatch":first,"checked_pixels":runs*512*512,"frames":records}

def one(exe,e,n,mode,rep,runs):
    stem=f"{e}-{n}-{mode}-{rep}"
    raw=OUT/(stem+".rgba")
    started=time.monotonic()
    with (OUT/(stem+".jsonl")).open("w") as f,(OUT/(stem+".stderr")).open("w") as log:
        subprocess.run([str(exe),str(n),mode,str(runs),str(raw)],stdout=f,stderr=log,check=True,timeout=600)
    data=[json.loads(l) for l in (OUT/(stem+".jsonl")).read_text().splitlines() if l.startswith("{")]
    assert len(data)==runs
    pixels=raw.read_bytes()
    oracle=validate_pixels(pixels,n,mode,runs)
    compressed=raw.with_suffix('.rgba.gz');compressed.write_bytes(gzip.compress(pixels,mtime=0));raw.unlink()
    return dict(engine=e,n=n,mode=mode,rep=rep,status="pass" if oracle["mismatch_pixels"]==0 else "oracle_mismatch",oracle=oracle,raw=compressed.name,sha256=hashlib.sha256(pixels).hexdigest(),samples=data,
                build_p50_ms=statistics.median(x["build_ms"] for x in data),
                render_readback_p50_ms=statistics.median(x["render_readback_ms"] for x in data),
                total_p50_ms=statistics.median(x["build_ms"]+x["render_readback_ms"] for x in data),
                wall_s=time.monotonic()-started)

def main():
    base.write("environment.json",{"pins":base.PINS,"scope":"Linux software Vulkan offscreen synchronous readback; opaque base and two clipped translucent source-over quads, moving masks and fixed/alternating painter order. Every timed frame checked against independent sRGB byte oracle tolerance 4/255. Not arbitrary blend operators, blur, transforms, hardware GPU or native presentation.","lab_sha":os.getenv("GITHUB_SHA"),"icd":os.getenv("VK_ICD_FILENAMES"),"runner":base.platform.platform(),"cpu":os.cpu_count()})
    bins={};builds={}
    for e in base.ENGINES:
        try:
            bins[e],seconds=build(e);builds[e]={"status":"built","seconds":seconds}
        except Exception as exc:builds[e]={"status":"failed","error":repr(exc)}
        base.write("build.json",builds)
    rows=[];pairs=[]
    for n in (64,256,1024):
        for mode in ("fixed-order","reverse-order"):
            for rep in range(3):
                by={}
                for e in (base.ENGINES if rep%2==0 else base.ENGINES[::-1]):
                    try:row=one(bins[e],e,n,mode,rep,21)
                    except Exception as exc:row=dict(engine=e,n=n,mode=mode,rep=rep,status="failed",error=repr(exc))
                    by[e]=row;rows.append(row);base.write("samples.json",rows)
                a,b=(by[e] for e in base.ENGINES)
                p={"n":n,"mode":mode,"rep":rep,"gpui":a["status"],"rune":b["status"],"status":"failed"}
                if "raw" in a and "raw" in b:
                    x=gzip.decompress((OUT/a["raw"]).read_bytes());y=gzip.decompress((OUT/b["raw"]).read_bytes())
                    assert len(x)==len(y)==21*512*512*4
                    xa=np.frombuffer(x,dtype=np.uint8).reshape(-1,4);ya=np.frombuffer(y,dtype=np.uint8).reshape(-1,4)
                    diff=int(np.any(np.abs(xa.astype(np.int16)-ya.astype(np.int16))>4,axis=1).sum())
                    p.update(status="pass" if a["status"]==b["status"]=="pass" else "oracle_mismatch",pixel_diff_fraction=diff/(21*512*512),gpui_ms=a["total_p50_ms"],rune_ms=b["total_p50_ms"],gpui_oracle=a["oracle"],rune_oracle=b["oracle"])
                    # Full-image differences are retained independently.
                    p["comparison_scope"]="every timed frame independently checked; pair differences diagnostic"
                pairs.append(p);base.write("pairs.json",pairs)
    return int(not pairs or any(p["status"]!="pass" for p in pairs))
if __name__=="__main__":sys.exit(main())
