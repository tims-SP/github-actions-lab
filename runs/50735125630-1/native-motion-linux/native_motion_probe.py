import json,pathlib,subprocess,sys,time,re
from PIL import Image
out=pathlib.Path(sys.argv[1])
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
def trial(engine):
    path=out/engine/"native-motion"
    path.mkdir()
    result={"engine":engine,"status":"fail","stages":[]}
    proc=None
    try:
        before=visible()
        with (path/"native.log").open("w") as log:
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
            g=geom(w)
            cmd("xdotool","windowfocus",w)
            cmd("xdotool","mousemove","--window",w,str(int(g["WIDTH"])//2),str(int(g["HEIGHT"])//2))
            for name,start,target in [("expand",40,220),("contract",220,40)]:
                stage={"name":name,"start":start,"target":target,"samples":[]}
                result["stages"].append(stage)
                t0=time.monotonic()
                cmd("xdotool","click","1")
                while time.monotonic()-t0<2.0:
                    assert proc.poll() is None,"process exited"
                    idx=len(stage["samples"])
                    t1=time.monotonic()
                    info=capture(w,path/f"{name}-{idx:03}.png")
                    stage["samples"].append({"capture_begin_ms":(t1-t0)*1000,"capture_end_ms":(time.monotonic()-t0)*1000,**info})
                    time.sleep(.015)
                widths=[s["width"] for s in stage["samples"]]
                assert all(s["contiguous"] for s in stage["samples"]),"bar not contiguous"
                assert len(set(x for x in widths if 45<x<215))>=2,("no multiple intermediate widths",widths)
                assert all(abs(x-target)<=2 for x in widths[-3:]) and len(widths)>=3,("did not settle",widths)
                (path/"result.json").write_text(json.dumps(result,indent=2))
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
for engine in ["rune","gpui"]:
    results.append(trial(engine))
    (out/"native-motion.json").write_text(json.dumps({"scope":"actual X11 click and screenshot width progression; native spring expand/contract, functional evidence only; screenshot observation not presentation timing or frame rate","results":results},indent=2))
assert all(r["status"]=="pass" for r in results),"native motion assertion failed"
