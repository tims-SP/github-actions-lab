"""Q11 fixed-work prolonged render/readback, reused R7 binaries, sampled CPU/RSS.
Does not measure idle, native scanout, real GPU, power or thermal behavior."""
import gzip,json,math,os,pathlib,statistics,subprocess,sys,time,traceback
from array import array
import psutil
import run as base
import gpu_pair
OUT=base.OUT
N=1024
FRAMES=int(os.getenv("STABILITY_FRAMES", "100000"))
DEADLINE_S=int(os.getenv("STABILITY_DEADLINE_S", "1800"))
assert FRAMES>=100000 and DEADLINE_S>0
MODE="moving"

def measure(e,exe):
    raw=OUT/(e+".rgba")
    log=OUT/(e+"-frames.jsonl")
    rss=[];started=time.monotonic();deadline=started+DEADLINE_S
    with log.open("w") as f,(OUT/(e+".stderr")).open("w") as err:
        p=psutil.Popen([str(exe),str(N),MODE,str(FRAMES),str(raw)],stdout=f,stderr=err)
        try:
            while p.poll() is None:
                try:
                    cpu=p.cpu_times()
                    rss.append({"s":time.monotonic()-started,"rss_bytes":p.memory_info().rss,"user_s":cpu.user,"system_s":cpu.system,"threads":p.num_threads()})
                except (psutil.NoSuchProcess,psutil.AccessDenied):pass
                if time.monotonic()>deadline:raise TimeoutError(f"{DEADLINE_S}s per engine deadline")
                time.sleep(1)
        finally:
            if p.poll() is None:p.kill()
            p.wait()
            process_wall=time.monotonic()-started
            base.write(e+"-resources.json",rss)
    assert p.returncode==0,f"exit {p.returncode}"
    # Stream raw JSONL so multi-million-frame runs do not retain Python dictionaries.
    times=array("d")
    with log.open() as frames:
        for line in frames:
            if not line.startswith("{"):continue
            r=json.loads(line)
            assert r["frame"]==len(times)+3
            assert all(math.isfinite(r[k]) and r[k]>=0 for k in ("build_ms","render_readback_ms"))
            times.append(r["build_ms"]+r["render_readback_ms"])
    assert len(times)==FRAMES
    pixels=raw.read_bytes()
    gpu_pair.validate_pixels(pixels,N,MODE,FRAMES+2)
    ordered=sorted(times)
    def q(f):return ordered[min(len(ordered)-1,math.ceil(len(ordered)*f)-1)]
    wall=process_wall
    steady=[r for r in rss if r["s"]>=min(30,wall*.1)]
    edge=max(1,len(steady)//10)
    early=statistics.median(r["rss_bytes"] for r in steady[:edge]) if steady else None
    late=statistics.median(r["rss_bytes"] for r in steady[-edge:]) if steady else None
    return {"status":"pass","engine":e,"frames":len(times),"wall_s":wall,
            "p50_ms":q(.5),"p95_ms":q(.95),"p99_ms":q(.99),"max_ms":ordered[-1],
            "first_10k_p50_ms":statistics.median(times[:10000]),"last_10k_p50_ms":statistics.median(times[-10000:]),
            "sampled_peak_rss_bytes":max((r["rss_bytes"] for r in rss),default=None),
            "steady_early_median_rss_bytes":early,"steady_late_median_rss_bytes":late,
            "steady_rss_delta_bytes":late-early if early is not None else None,
            "last_sample_cpu_s":rss[-1]["user_s"]+rss[-1]["system_s"] if rss else None,
            "resource_samples":len(rss),"long_run_5min_observed":wall>=300,
            "long_run_30min_observed":wall>=1800,"long_run_60min_observed":wall>=3600}

def main():
    base.write("environment.json",{"pins":base.PINS,"lab_sha":os.getenv("GITHUB_SHA"),"scope":"Fixed-frame software Vulkan moving-rectangle workload, synchronous readback. Each frame center validated; final full image oracle. Actual duration reported; no idle, physical GPU, power or leak-free claim.","frame_count":FRAMES,"deadline_s_per_engine":DEADLINE_S,"rectangles":N,"icd":os.getenv("VK_ICD_FILENAMES")})
    rows=[];builds={};bins={}
    for e in base.ENGINES:
        try:
            bins[e],seconds=gpu_pair.build(e)
            builds[e]={"status":"built","seconds":seconds}
        except Exception as exc:builds[e]={"status":"failed","error":repr(exc)}
        base.write("build.json",builds)
    for e in base.ENGINES:
        try:row=measure(e,bins[e])
        except Exception as exc:
            row={"engine":e,"status":"failed","error":repr(exc)}
            (OUT/(e+"-failure.txt")).write_text(traceback.format_exc())
        rows.append(row);base.write("stability.json",rows)
    if all(r["status"]=="pass" for r in rows):
        a,b=((OUT/(e+".rgba")).read_bytes() for e in base.ENGINES)
        diff=sum(any(abs(a[i+k]-b[i+k])>3 for k in range(4)) for i in range(0,len(a),4))
        base.write("pair.json",{"status":"pass" if diff==0 else "failed","pixel_diff_fraction":diff/(512*512),"frames_per_engine":FRAMES})
    else:diff=None
    for path in list(OUT.glob("*-frames.jsonl"))+list(OUT.glob("*.rgba")):
        with path.open("rb") as src,gzip.open(str(path)+".gz","wb") as dst:
            __import__("shutil").copyfileobj(src,dst)
        path.unlink()
    return int(diff!=0)
if __name__=="__main__":sys.exit(main())
