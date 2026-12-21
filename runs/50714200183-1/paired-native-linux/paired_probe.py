import json, os, pathlib, subprocess, sys, time, statistics
import psutil
from PIL import Image
out=pathlib.Path(sys.argv[1])
def cmd(*args):
    return subprocess.check_output(args,text=True,timeout=15).strip()
def visible():
    try: return set(cmd("xdotool","search","--onlyvisible","--name",".*").splitlines())
    except subprocess.CalledProcessError: return set()
def geometry(w):
    return dict(s.split("=",1) for s in cmd("xdotool","getwindowgeometry","--shell",w).splitlines() if "=" in s)
def capture(w,p):
    subprocess.run(["import","-window",w,str(p)],check=True,timeout=15)
    with Image.open(p) as im:
        im=im.convert("RGB")
        x,y=im.width//2,im.height//2
        pix=list(im.crop((x-5,y-5,x+6,y+6)).getdata())
        return [round(sum(p[i] for p in pix)/len(pix)) for i in range(3)]
def match(actual,expected):
    return max(abs(a-b) for a,b in zip(actual,expected))<=25
expected=[[255,0,0],[0,0,255]]
def trial(engine, label):
    path=out/engine/label
    path.mkdir()
    before=visible()
    exe=(out/engine/"executable.txt").read_text().strip()
    result={"engine":engine,"label":label,"status":"fail","samples":[]}
    proc=None
    try:
        with (path/"native.log").open("w") as log:
            t0=time.monotonic()
            proc=subprocess.Popen([exe],stdout=log,stderr=subprocess.STDOUT,cwd=str(path))
            p=psutil.Process(proc.pid)
            deadline=t0+45
            positioned=None
            while time.monotonic()<deadline:
                assert proc.poll() is None,("app exited",proc.returncode)
                candidates=[]
                for w in sorted(visible()-before):
                    g=geometry(w)
                    if 280<=int(g["WIDTH"])<=480 and 180<=int(g["HEIGHT"])<=360:
                        candidates.append(w)
                if len(candidates)==2:
                    if positioned!=candidates:
                        for i,w in enumerate(candidates):
                            cmd("xdotool","windowmove",w,str(80+480*i),"100")
                        positioned=candidates
                    colors=[capture(w,path/("ready-"+str(i)+".png")) for i,w in enumerate(candidates)]
                    if all(any(match(c,e) for c in colors) for e in expected):
                        result["ready_observed_ms"]=(time.monotonic()-t0)*1000
                        result["ready_colors"]=colors
                        result["windows"]=[geometry(w) for w in candidates]
                        break
                time.sleep(.05)
            assert "ready_observed_ms" in result, "two colored windows not observed"
            def snapshot():
                cpu=p.cpu_times()
                return {"t":time.monotonic(),"cpu_s":cpu.user+cpu.system,"rss_bytes":p.memory_info().rss,"threads":p.num_threads()}
            # Exclude launch and screenshot work from idle interval.
            time.sleep(2)
            start=time.monotonic()
            for i in range(21):
                time.sleep(max(0,start+i*.5-time.monotonic()))
                assert proc.poll() is None
                result["samples"].append(snapshot())
            first,last=result["samples"][0],result["samples"][-1]
            result["idle_cpu_one_core_pct"]=100*(last["cpu_s"]-first["cpu_s"])/(last["t"]-first["t"])
            result["idle_rss_median_bytes"]=statistics.median(s["rss_bytes"] for s in result["samples"])
            result["idle_rss_peak_bytes"]=max(s["rss_bytes"] for s in result["samples"])
            result["final_colors"]=[capture(w,path/("final-"+str(i)+".png")) for i,w in enumerate(candidates)]
            assert all(any(match(c,e) for c in result["final_colors"]) for e in expected)
            assert proc.poll() is None
            result["status"]="pass"
    except Exception as e:
        result["error"]=repr(e)
    finally:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try: proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill(); proc.wait()
        (path/"result.json").write_text(json.dumps(result,indent=2))
    return result
# One excluded warm-up each; ABBA order repeated three times gives six measured launches per engine.
order=["rune","gpui"]+["rune","gpui","gpui","rune"]*3
results=[]
for i,engine in enumerate(order):
    label=("warmup-" if i<2 else "trial-")+str(i)
    results.append(trial(engine,label))
    (out/"paired.json").write_text(json.dumps({"scope":"same runner, same two-window fixture, warm repeated process starts, software Vulkan X11; observed readiness includes polling/moving/capture; process RSS and CPU only; no physical GPU or cold boot", "results":results},indent=2))
    time.sleep(1)
assert all(r["status"]=="pass" for r in results), "one or more trials failed; see paired.json"
