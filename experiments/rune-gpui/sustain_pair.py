"""Ten-minute 60 Hz target, matched scene, streaming evidence retention."""
import json,os,sys,subprocess,time,statistics,pathlib,shutil,gzip,hashlib
import numpy as np
import run as base
import layer_pair as oracle
import psutil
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
    shutil.copyfile(base.HERE/("sustain_"+e+".rs"),fx/"src/main.rs")
    shutil.copyfile(src/"Cargo.lock",fx/"Cargo.lock")
    t=time.monotonic()
    base.command(["cargo","+"+base.PINS["rust"],"build","--release","-j","2"],fx,log)
    shutil.copyfile(fx/"Cargo.lock",OUT/(e+"-gpu-Cargo.lock"))
    return fx/"target/release"/("gpu-"+e), time.monotonic()-t


def one(exe,e,rep,runs=36000):
    stem=f"{e}-{rep}"
    raw=OUT/(stem+".rgba")
    started=time.monotonic(); trace=[]
    with (OUT/(stem+".jsonl")).open("w") as f,(OUT/(stem+".stderr")).open("w") as log:
        child=subprocess.Popen([str(exe),"256","reverse-order",str(runs),str(raw)],stdout=f,stderr=log)
        proc=psutil.Process(child.pid)
        try:
            while child.poll() is None:
                if time.monotonic()-started>runs/60+90: raise TimeoutError(stem)
                try:
                    ct=proc.cpu_times()
                    trace.append({"elapsed_s":time.monotonic()-started,"rss":proc.memory_info().rss,"cpu_s":ct.user+ct.system,"threads":proc.num_threads()})
                except psutil.NoSuchProcess: break
                time.sleep(0.5)
        finally:
            if child.poll() is None: child.kill()
            rc=child.wait()
            base.write(stem+"-resources.json",trace)
        if rc: raise RuntimeError(f"{stem} exit {rc}")
    data=[json.loads(l) for l in (OUT/(stem+".jsonl")).read_text().splitlines() if l.startswith("{")]
    assert [x["frame"] for x in data]==list(range(3,runs+3))
    chosen=[f for f in range(3,runs+3) if (f-3)%3600<2 or f>=runs+1]
    pixels=raw.read_bytes()
    assert len(pixels)==len(chosen)*512*512*4
    arr=np.frombuffer(pixels,dtype=np.uint8).reshape(len(chosen),512,512,4)
    checks=[]
    for f,image in zip(chosen,arr):
        want,_=oracle.expected(256,"reverse-order",f)
        delta=np.abs(image.astype(np.int16)-want)
        checks.append({"frame":f,"mismatch_pixels":int(np.any(delta>4,axis=-1).sum()),"max_channel_delta":int(delta.max())})
    (OUT/(stem+".rgba.gz")).write_bytes(gzip.compress(pixels,mtime=0));raw.unlink()
    hashes={str(k):sorted({x["hash"] for x in data if x["frame"]%2==k}) for k in (0,1)}
    ms=sorted(x["build_ms"]+x["render_readback_ms"] for x in data)
    a=[x["rss"] for x in trace if 30<=x["elapsed_s"]<60];b=[x["rss"] for x in trace if 540<=x["elapsed_s"]<600]
    elapsed=[x["elapsed_ms"] for x in data]
    intervals=sorted(y-x for x,y in zip(elapsed,elapsed[1:]))
    windows=[{"start_s":i,"median_rss":statistics.median(vals)} for i in range(0,600,60) if (vals:=[x["rss"] for x in trace if i<=x["elapsed_s"]<i+60])]
    assert a and b
    return {"engine":e,"rep":rep,"status":"pass" if all(len(v)==1 for v in hashes.values()) and all(x["mismatch_pixels"]==0 for x in checks) else "pixel_or_hash_mismatch","frames":len(data),"hashes":hashes,"oracle":checks,"p50_ms":statistics.median(ms),"p99_ms":ms[int(.99*(len(ms)-1))],"max_ms":max(ms),"over_16_67ms":sum(v>16.666667 for v in ms),"frame_interval_p99_ms":intervals[int(.99*(len(intervals)-1))],"frame_interval_max_ms":max(intervals),"frame_intervals_over_33_33ms":sum(v>33.333333 for v in intervals),"measured_span_s":elapsed[-1]/1000,"rss_windows":windows,"wall_s":time.monotonic()-started,"rss_early_median":statistics.median(a),"rss_late_median":statistics.median(b),"rss_peak":max(x["rss"] for x in trace),"cpu_s_last":trace[-1]["cpu_s"]}

def main():
    base.write("environment.json",{"pins":base.PINS,"scope":"600-second target, 36000 frames, 60Hz pacing with measured completion intervals and streamed oracle samples, 256 cells / 768 quads, software Vulkan synchronous readback; each frame hash checked for stable parity, independent full pixel oracle sampled; process RSS/CPU, not hardware power or presentation FPS","lab_sha":os.getenv("GITHUB_SHA"),"runner":base.platform.platform()})
    bins={};builds={}
    for e in base.ENGINES:
        try:
            bins[e],seconds=build(e);builds[e]={"status":"built","seconds":seconds}
        except Exception as exc:builds[e]={"status":"failed","error":repr(exc)}
        base.write("build.json",builds)
    rows=[]
    for rep in range(2):
        for e in (base.ENGINES if rep%2==0 else base.ENGINES[::-1]):
            try:row=one(bins[e],e,rep)
            except Exception as exc:row={"engine":e,"rep":rep,"status":"failed","error":repr(exc)}
            rows.append(row);base.write("samples.json",rows)
    return int(len(rows)!=4 or any(r["status"]!="pass" for r in rows) or any(r["hashes"]!=rows[0]["hashes"] for r in rows))
if __name__=="__main__":sys.exit(main())
