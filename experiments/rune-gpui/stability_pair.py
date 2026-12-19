"""Q11 fixed-work prolonged render/readback, reused R7 binaries, sampled CPU/RSS.
Does not measure idle, native scanout, real GPU, power or thermal behavior."""
import gzip,json,math,os,pathlib,statistics,subprocess,sys,time,traceback
import psutil
import run as base
import gpu_pair
OUT=base.OUT
N=1024
FRAMES=100000
MODE="moving"

def measure(e,exe):
    raw=OUT/(e+".rgba")
    log=OUT/(e+"-frames.jsonl")
    rss=[];started=time.monotonic();deadline=started+1800
    with log.open("w") as f,(OUT/(e+".stderr")).open("w") as err:
        p=psutil.Popen([str(exe),str(N),MODE,str(FRAMES),str(raw)],stdout=f,stderr=err)
        try:
            while p.poll() is None:
                try:
                    cpu=p.cpu_times()
                    rss.append({"s":time.monotonic()-started,"rss_bytes":p.memory_info().rss,"user_s":cpu.user,"system_s":cpu.system,"threads":p.num_threads()})
                except (psutil.NoSuchProcess,psutil.AccessDenied):pass
                if time.monotonic()>deadline:raise TimeoutError("30 minute per engine deadline")
                time.sleep(1)
        finally:
            if p.poll() is None:p.kill()
            p.wait()
            base.write(e+"-resources.json",rss)
    assert p.returncode==0,f"exit {p.returncode}"
    rows=[json.loads(l) for l in log.read_text().splitlines() if l.startswith("{")]
    assert len(rows)==FRAMES
    assert [r["frame"] for r in rows]==list(range(3,FRAMES+3))
    assert all(math.isfinite(r["build_ms"]) and math.isfinite(r["render_readback_ms"]) and min(r["build_ms"],r["render_readback_ms"])>=0 for r in rows)
    pixels=raw.read_bytes()
    gpu_pair.validate_pixels(pixels,N,MODE,FRAMES+2)
    times=[r["build_ms"]+r["render_readback_ms"] for r in rows]
    def q(xs,f):return sorted(xs)[min(len(xs)-1,math.ceil(len(xs)*f)-1)]
    wall=time.monotonic()-started
    steady=[r for r in rss if r["s"]>=min(30,wall*.1)]
    edge=max(1,len(steady)//10)
    early=statistics.median(r["rss_bytes"] for r in steady[:edge]) if steady else None
    late=statistics.median(r["rss_bytes"] for r in steady[-edge:]) if steady else None
    return {"status":"pass","engine":e,"frames":len(rows),"wall_s":wall,
            "p50_ms":q(times,.5),"p95_ms":q(times,.95),"p99_ms":q(times,.99),"max_ms":max(times),
            "first_10k_p50_ms":statistics.median(times[:10000]),"last_10k_p50_ms":statistics.median(times[-10000:]),
            "sampled_peak_rss_bytes":max((r["rss_bytes"] for r in rss),default=None),
            "steady_early_median_rss_bytes":early,"steady_late_median_rss_bytes":late,
            "steady_rss_delta_bytes":late-early if early is not None else None,
            "last_sample_cpu_s":rss[-1]["user_s"]+rss[-1]["system_s"] if rss else None,
            "resource_samples":len(rss),"long_run_5min_observed":wall>=300}

def main():
    base.write("environment.json",{"pins":base.PINS,"lab_sha":os.getenv("GITHUB_SHA"),"scope":"Fixed 100000-frame software Vulkan moving-rectangle workload, synchronous readback. Each frame center validated; final full image oracle. Actual duration reported; no idle, physical GPU, power or leak-free claim.","frame_count":FRAMES,"rectangles":N,"icd":os.getenv("VK_ICD_FILENAMES")})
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
