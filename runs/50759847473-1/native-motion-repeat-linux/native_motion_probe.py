import json,pathlib,subprocess,sys,time,re,os
from PIL import Image
import psutil
out=pathlib.Path(sys.argv[1])
batch=sys.argv[2]
sequence,wait_label=batch.split("-")
wait_s={"early":0.5,"late":2.5}[wait_label]
order={"abba":["rune","gpui","gpui","rune"],"baab":["gpui","rune","rune","gpui"]}[sequence]
def cmd(*args):
    return subprocess.check_output(args,text=True,timeout=20).strip()
def visible():
    try:return set(cmd("xdotool","search","--onlyvisible","--name",".*").splitlines())
    except subprocess.CalledProcessError:return set()
def geom(w):
    return dict(s.split("=",1) for s in cmd("xdotool","getwindowgeometry","--shell",w).splitlines() if "=" in s)
def capture(w,p):
    subprocess.run(["import","-window",w,str(p)],check=True,timeout=20)
    with Image.open(p) as im:
        im=im.convert("RGB")
        ww,hh=im.size
        xs=[x for x in range(ww) if (lambda c:c[0]>=230 and c[1]<=25 and c[2]<=25)(im.getpixel((x,hh//2)))]
        return {"size":[ww,hh],"width":len(xs),"contiguous":bool(xs) and xs[-1]-xs[0]+1==len(xs)}
def trial(engine, trial_id):
    path=out/engine/f"native-motion-{trial_id:02}"
    path.mkdir()
    result={"engine":engine,"trial":trial_id,"batch":batch,"wait_after_initial_s":wait_s,"status":"fail","stages":[]}
    proc=None
    try:
        before=visible()
        with (path/"native.log").open("w") as log:
            launch_t=time.monotonic()
            proc=subprocess.Popen([(out/engine/"executable.txt").read_text().strip()],stdout=log,stderr=subprocess.STDOUT,cwd=path)
            until=time.monotonic()+45
            w=None
            while time.monotonic()<until:
                assert proc.poll() is None,"process exited before readiness"
                for candidate in sorted(visible()-before):
                    g=geom(candidate)
                    if 280<=int(g["WIDTH"])<=480 and 200<=int(g["HEIGHT"])<=340:
                        w=candidate
                        break
                if w:
                    info=capture(w,path/"initial.png")
                    if info["contiguous"] and abs(info["width"]-40)<=2:break
                time.sleep(.15)
            else:raise AssertionError("initial bar not ready")
            result["initial"]=info
            ready_t=time.monotonic()
            observer=psutil.Process(proc.pid)
            result["launch_to_initial_ms"]=(ready_t-launch_t)*1000
            result["cpu_at_initial_s"]=sum(observer.cpu_times()[:2])
            time.sleep(wait_s)
            result["cpu_after_wait_s"]=sum(observer.cpu_times()[:2])
            g=geom(w)
            cmd("xdotool","windowfocus",w)
            cmd("xdotool","mousemove","--window",w,str(int(g["WIDTH"])//2),str(int(g["HEIGHT"])//2))
            for name,start,target in [("expand",40,220),("contract",220,40)]:
                stage={"name":name,"start":start,"target":target,"samples":[]}
                result["stages"].append(stage)
                observer=psutil.Process(proc.pid)
                stage["cpu_before_s"]=sum(observer.cpu_times()[:2])
                t0=time.monotonic()
                stage["since_initial_ms"]=(t0-ready_t)*1000
                cmd("xdotool","click","--delay","0","1")
                stage["input_return_ms"]=(time.monotonic()-t0)*1000
                while time.monotonic()-t0<2.0:
                    assert proc.poll() is None,"process exited"
                    idx=len(stage["samples"])
                    t1=time.monotonic()
                    info=capture(w,path/f"{name}-{idx:03}.png")
                    t2=time.monotonic()
                    events_now=re.findall(r"LAB_EVENT (true|false)",(path/"native.log").read_text(errors="replace"))
                    if len(events_now)>=(1 if name=="expand" else 2) and "event_observed_ms" not in stage:
                        stage["event_observed_ms"]=(time.monotonic()-t0)*1000
                    stage["samples"].append({"capture_begin_ms":(t1-t0)*1000,"capture_end_ms":(t2-t0)*1000,"cpu_s":sum(observer.cpu_times()[:2]),**info})
                    time.sleep(.015)
                widths=[s["width"] for s in stage["samples"]]
                stage["distinct_widths"]=len(set(widths))
                stage["first_changed_capture_end_ms"]=next((s["capture_end_ms"] for s in stage["samples"] if abs(s["width"]-start)>2),None)
                stage["first_within_2px_capture_end_ms"]=next((s["capture_end_ms"] for s in stage["samples"] if abs(s["width"]-target)<=2),None)
                streak=[]
                for s in stage["samples"]:
                    if abs(s["width"]-target)<=2 or abs(s["width"]-start)<=2:
                        if len(streak)>1: stage.setdefault("intermediate_plateaus",[]).append({"width":streak[0]["width"],"span_ms":streak[-1]["capture_begin_ms"]-streak[0]["capture_begin_ms"]})
                        streak=[]
                    elif streak and s["width"]!=streak[-1]["width"]:
                        if len(streak)>1: stage.setdefault("intermediate_plateaus",[]).append({"width":streak[0]["width"],"span_ms":streak[-1]["capture_begin_ms"]-streak[0]["capture_begin_ms"]})
                        streak=[s]
                    else: streak.append(s)
                stage["max_intermediate_plateau_ms"]=max((p["span_ms"] for p in stage.get("intermediate_plateaus",[])),default=0)
                (path/"result.json").write_text(json.dumps(result,indent=2))
                assert all(s["contiguous"] for s in stage["samples"]),"bar not contiguous"
                assert len(set(x for x in widths if 45<x<215))>=2,("no multiple intermediate widths",widths)
                assert all(abs(x-target)<=2 for x in widths[-3:]) and len(widths)>=3,("did not settle",widths)
            events=re.findall(r"LAB_EVENT (true|false)",(path/"native.log").read_text(errors="replace"))
            result["events"]=events
            assert events==["true","false"],events
            result["status"]="pass"
    except Exception as e:
        result["error"]=repr(e)
    finally:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
        (path/"result.json").write_text(json.dumps(result,indent=2))
    return result
results=[]
offset={"abba-early":1,"baab-late":5,"abba-late":9,"baab-early":13}[batch]
for trial_id,engine in enumerate(order,offset):
    results.append(trial(engine,trial_id))
    (out/f"native-motion-{batch}.json").write_text(json.dumps({"scope":"actual X11 clicks; independent Xvfb per batch; screenshot and log-observation timing, not presentation timing","batch":batch,"results":results},indent=2))
assert all(r["status"]=="pass" for r in results),"native motion assertion failed"
