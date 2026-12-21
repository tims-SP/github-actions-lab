import json, pathlib, subprocess, sys, time, re, itertools
from PIL import Image
out=pathlib.Path(sys.argv[1])
def cmd(*args):
    return subprocess.check_output(args,text=True,timeout=20).strip()
def visible():
    try: return set(cmd("xdotool","search","--onlyvisible","--name",".*").splitlines())
    except subprocess.CalledProcessError: return set()
def geom(w):
    return dict(s.split("=",1) for s in cmd("xdotool","getwindowgeometry","--shell",w).splitlines() if "=" in s)
palette=[(255,0,0),(0,0,255),(0,255,0),(255,255,0),(0,255,255),(255,0,255)]
def capture(w,p):
    subprocess.run(["import","-window",w,str(p)],check=True,timeout=20)
    with Image.open(p) as im:
        im=im.convert("RGB")
        width,height=im.size
        ids=[]
        for y in range(20,height-20):
            rgb=im.getpixel((width//2,y))
            ds=[max(abs(a-b) for a,b in zip(rgb,c)) for c in palette]
            ids.append(ds.index(min(ds)) if min(ds)<=25 else -1)
        runs=[(k,len(list(g))) for k,g in itertools.groupby(ids)]
        # Only full interior color bands, not clipped boundary rows.
        middle=runs[1:-1]
        valid=[(k,n) for k,n in middle if k>=0 and 18<=n<=22]
        return {"size":[width,height],"bands":runs,"full_bands":valid,
                "sequence_ok":len(valid)>=10 and all(b[0]==(a[0]+1)%6 for a,b in zip(valid,valid[1:]))}
def read_log(path):
    data=path.read_text(errors="replace")
    ranges=[(int(a),int(b)) for a,b in re.findall(r"LAB_VISIBLE (\d+) (\d+)",data) if int(b)-int(a)>=5]
    builds=[int(i) for i in re.findall(r"LAB_BUILD (\d+)",data)]
    return ranges,builds
def trial(engine):
    path=out/engine/"native-scroll"
    path.mkdir()
    before=visible()
    result={"engine":engine,"status":"fail","stages":[]}
    proc=None
    try:
        with (path/"native.log").open("w") as log:
            proc=subprocess.Popen([(out/engine/"executable.txt").read_text().strip()],stdout=log,stderr=subprocess.STDOUT,cwd=path)
            w=None
            until=time.monotonic()+45
            while time.monotonic()<until:
                assert proc.poll() is None, "process exited before readiness"
                for candidate in sorted(visible()-before):
                    g=geom(candidate)
                    if 280<=int(g["WIDTH"])<=480 and 360<=int(g["HEIGHT"])<=520:
                        w=candidate
                        break
                if w and read_log(path/"native.log")[0]:
                    info=capture(w,path/"readiness.png")
                    if info["sequence_ok"]: break
                time.sleep(.15)
            else: raise AssertionError("list not ready")
            g=geom(w)
            cmd("xdotool","windowfocus",w)
            cmd("xdotool","mousemove","--window",w,str(int(g["WIDTH"])//2),str(int(g["HEIGHT"])//2))
            for name,button,count in [("initial",None,0),("down1","5",8),("down2","5",8),("return","4",40)]:
                if button:
                    cmd("xdotool","click","--repeat",str(count),"--delay","60",button)
                time.sleep(2.5)
                assert proc.poll() is None, "process exited"
                info=capture(w,path/(name+".png"))
                ranges,builds=read_log(path/"native.log")
                stage={"name":name,"pixels":info,"latest_visible_range":ranges[-1] if ranges else None,
                       "visible_range_count":len(ranges),"build_count":len(builds),"unique_rows_built":len(set(builds)),
                       "max_reported_visible_count":max((b-a for a,b in ranges),default=0)}
                result["stages"].append(stage)
                (path/"result.json").write_text(json.dumps(result,indent=2))
            s=result["stages"]
            tops=[a["latest_visible_range"][0] for a in s]
            assert all(a["pixels"]["sequence_ok"] for a in s), "bad color or row geometry"
            assert tops[0]==0 and tops[0]<tops[1]<tops[2] and tops[3]==0,("scroll range progression",tops)
            assert s[0]["pixels"]["bands"]==s[-1]["pixels"]["bands"],"initial/return scan differs"
            assert s[0]["unique_rows_built"]<200 and 0<s[-1]["unique_rows_built"]<2000,"unbounded row construction"
            assert all(0<a["max_reported_visible_count"]<200 for a in s),"unbounded visible range"
            result["status"]="pass"
    except Exception as e:
        result["error"]=repr(e)
    finally:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try: proc.wait(timeout=5)
            except subprocess.TimeoutExpired: proc.kill(); proc.wait()
        (path/"result.json").write_text(json.dumps(result,indent=2))
    return result
results=[]
for engine in ["rune","gpui"]:
    results.append(trial(engine))
    (out/"native-scroll.json").write_text(json.dumps({"scope":"10000 fixed rows, actual X11 mouse wheel, color/geometry and visible range, functional only; no variable heights or performance ranking","results":results},indent=2))
assert all(r["status"]=="pass" for r in results),"native scroll assertion failed"
