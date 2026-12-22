import json, pathlib, subprocess, sys, time, statistics
import psutil, Quartz as Q
from AppKit import NSRunningApplication
from PIL import Image
out=pathlib.Path(sys.argv[1])
def owned_windows(pid):
    rows=Q.CGWindowListCopyWindowInfo(Q.kCGWindowListOptionAll,Q.kCGNullWindowID) or []
    return [w for w in rows if int(w.get('kCGWindowOwnerPID',-1))==pid]
def describe(w):
    return {'id':int(w['kCGWindowNumber']),'layer':int(w.get('kCGWindowLayer',-1)),'onscreen':bool(w.get('kCGWindowIsOnscreen',False)),'bounds':dict(w['kCGWindowBounds']),'name':str(w.get('kCGWindowName','')),'alpha':float(w.get('kCGWindowAlpha',0))}
def windows(pid):
    flags=Q.kCGWindowListOptionOnScreenOnly | Q.kCGWindowListExcludeDesktopElements
    rows=Q.CGWindowListCopyWindowInfo(flags,Q.kCGNullWindowID) or []
    found=[]
    for w in rows:
        if int(w.get("kCGWindowOwnerPID",-1))!=pid or int(w.get("kCGWindowLayer",-1))!=0:
            continue
        b=w["kCGWindowBounds"]
        if 470<=b["Width"]<=490 and 430<=b["Height"]<=480:
            found.append(w)
    return sorted(found,key=lambda w:int(w["kCGWindowNumber"]))
def capture(w,p):
    subprocess.run(["screencapture","-x","-o","-l",str(w["kCGWindowNumber"]),str(p)],check=True,timeout=15)
    with Image.open(p) as im:
        im=im.convert("RGB")
        x,y=im.width//2,im.height//2
        pixels=list(im.crop((x-5,y-5,x+6,y+6)).getdata())
        return [round(sum(px[i] for px in pixels)/len(pixels)) for i in range(3)]
def valid(colors):
    return len(colors)==2 and all(any(max(abs(a-b) for a,b in zip(c,e))<=25 for c in colors) for e in ([255,0,0],[0,0,255]))
def trial(engine,label):
    path=out/engine/label
    path.mkdir()
    exe=(out/engine/"executable.txt").read_text().strip()
    result={"engine":engine,"label":label,"status":"fail","samples":[],"capture_errors":[],"window_observations":[],"activation_attempted":False}
    proc=None
    try:
        with (path/"native.log").open("w") as log:
            t0=time.monotonic()
            proc=subprocess.Popen([exe],stdout=log,stderr=subprocess.STDOUT,cwd=str(path))
            p=psutil.Process(proc.pid)
            next_diag=0
            while time.monotonic()-t0<60:
                assert proc.poll() is None,("app exited",proc.returncode)
                candidates=windows(proc.pid)
                elapsed=time.monotonic()-t0
                if elapsed>=next_diag:
                    app=NSRunningApplication.runningApplicationWithProcessIdentifier_(proc.pid)
                    result['window_observations'].append({'elapsed_s':elapsed,'owned':[describe(w) for w in owned_windows(proc.pid)],'candidate_ids':[int(w['kCGWindowNumber']) for w in candidates],'activation_policy':int(app.activationPolicy()) if app is not None else None,'active':bool(app.isActive()) if app is not None else None,'rss_bytes':p.memory_info().rss,'threads':p.num_threads()})
                    next_diag=elapsed+1
                if len(candidates)==2:
                    try:
                        colors=[capture(w,path/("ready-"+str(i)+".png")) for i,w in enumerate(candidates)]
                        if valid(colors):
                            result.update(ready_observed_ms=(time.monotonic()-t0)*1000,ready_colors=colors,windows=[{"id":int(w["kCGWindowNumber"]),"bounds":dict(w["kCGWindowBounds"])} for w in candidates])
                            break
                    except (OSError,subprocess.SubprocessError) as exc:
                        result["capture_errors"].append(repr(exc))
                if elapsed>=5 and not result['activation_attempted']:
                    result['activation_attempted']=True
                    app=NSRunningApplication.runningApplicationWithProcessIdentifier_(proc.pid)
                    result['activation_return']=bool(app.activateWithOptions_(1<<1)) if app is not None else None
                time.sleep(.1)
            if 'ready_observed_ms' not in result:
                for w in owned_windows(proc.pid):
                    if int(w.get('kCGWindowLayer',-1))==0:
                        try: capture(w,path/('diagnostic-'+str(w['kCGWindowNumber'])+'.png'))
                        except Exception as exc: result['capture_errors'].append(repr(exc))
            assert "ready_observed_ms" in result,"two PID-owned colored windows not observed"
            time.sleep(2)
            start=time.monotonic()
            for i in range(21):
                time.sleep(max(0,start+i*.5-time.monotonic()))
                assert proc.poll() is None
                cpu=p.cpu_times()
                result["samples"].append({"t":time.monotonic(),"cpu_s":cpu.user+cpu.system,"rss_bytes":p.memory_info().rss,"threads":p.num_threads()})
            first,last=result["samples"][0],result["samples"][-1]
            result.update(idle_cpu_one_core_pct=100*(last["cpu_s"]-first["cpu_s"])/(last["t"]-first["t"]),idle_rss_median_bytes=statistics.median(s["rss_bytes"] for s in result["samples"]),idle_rss_peak_bytes=max(s["rss_bytes"] for s in result["samples"]))
            final=windows(proc.pid)
            assert [int(w["kCGWindowNumber"]) for w in final]==[w["id"] for w in result["windows"]],"window identity changed"
            result["final_colors"]=[capture(w,path/("final-"+str(i)+".png")) for i,w in enumerate(final)]
            assert valid(result["final_colors"]),"final colors not as expected"
            assert proc.poll() is None
            result["status"]="pass"
    except Exception as exc:
        result["error"]=repr(exc)
    finally:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
        (path/"result.json").write_text(json.dumps(result,indent=2))
    return result
order=["rune","gpui"]+["rune","gpui","gpui","rune"]*3
results=[]
scope="Same hosted macOS runner and R38-derived two-window fixture; both request 480x440 to exceed observed Rune 420x400 minimum. Quartz outer bounds are recorded; do not claim equal client area or a fair resource ratio if actual drawable sizes differ. One excluded warmup each, six measured launches each. PID-owned Quartz window capture, center color correctness, observed readiness includes capture/polling; 10s process-only idle CPU/RSS/thread samples. R60 records all PID-owned windows, activation policy and process state; one activation attempt after 5s if not ready. Assisted readiness must not be pooled with unassisted readiness. Not cold start, physical GPU verification, power, scanout or input evidence. Do not compare timing with Linux readiness polling."
for i,engine in enumerate(order):
    label=("warmup-" if i<2 else "trial-")+str(i)
    row=trial(engine,label)
    results.append(row)
    (out/"paired.json").write_text(json.dumps({"scope":scope,"results":results},indent=2))
    print(engine,label,row["status"],row.get("error",""),flush=True)
    time.sleep(1)
assert all(r["status"]=="pass" for r in results),"one or more trials failed; see paired.json"
