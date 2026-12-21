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
heights=[16,24,32,40,48,56]
palette=[(255,0,0),(0,0,255),(0,255,0),(255,255,0),(0,255,255),(255,0,255)]
def capture(w,p,expanded=False):
    subprocess.run(["import","-window",w,str(p)],check=True,timeout=20)
    with Image.open(p) as im:
        im=im.convert("RGB")
        width,height=im.size
        ids=[]
        for y in range(52,height-20):
            rgb=im.getpixel((width//2,y))
            ds=[max(abs(a-b) for a,b in zip(rgb,c)) for c in palette]
            ids.append(ds.index(min(ds)) if min(ds)<=25 else -1)
        runs=[(k,len(list(g))) for k,g in itertools.groupby(ids)]
        # Only full interior color bands, not clipped boundary rows.
        middle=runs[1:-1]
        expected=[h+(12 if expanded and i in (1,4) else 0) for i,h in enumerate(heights)]
        valid=[(k,n) for k,n in middle if k>=0 and abs(n-expected[k])<=2]
        return {"size":[width,height],"bands":runs,"full_bands":valid,
                "sequence_ok":len(valid)>=6 and len(valid)==len(middle) and any(k in (1,4) for k,n in valid) and all(b[0]==(a[0]+1)%6 for a,b in zip(valid,valid[1:]))}
def read_log(path):
    data=path.read_text(errors="replace")
    tops=[int(a) for a in re.findall(r"LAB_TOP (\d+)",data)]
    builds=[int(i) for i in re.findall(r"LAB_BUILD (\d+)",data)]
    return tops,builds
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
                    if 280<=int(g["WIDTH"])<=480 and 420<=int(g["HEIGHT"])<=520:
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
            expanded=False
            expected_toggles=[]
            for name,button,count in [("initial",None,0),("expand-top","toggle",0),("shrink-top","toggle",0),("down1","5",8),("expand-scrolled","toggle",0),("down2","5",8),("return-expanded","4",60),("shrink-return","toggle",0)]:
                if button=="toggle":
                    cmd("xdotool","mousemove","--window",w,"160","16","click","1")
                    expanded=not expanded
                    expected_toggles.append(str(expanded).lower())
                elif button:
                    cmd("xdotool","mousemove","--window",w,"160","232")
                    cmd("xdotool","click","--repeat",str(count),"--delay","60",button)
                time.sleep(2.5)
                assert proc.poll() is None, "process exited"
                info=capture(w,path/(name+".png"),expanded)
                toggles=re.findall(r"LAB_TOGGLE (true|false)",(path/"native.log").read_text(errors="replace"))
                tops,builds=read_log(path/"native.log")
                stage={"name":name,"expanded":expanded,"toggles":toggles,"expected_toggles":expected_toggles.copy(),"pixels":info,"latest_top":tops[-1] if tops else None,
                       "top_observation_count":len(tops),"build_count":len(builds),"unique_rows_built":len(set(builds))}
                result["stages"].append(stage)
                (path/"result.json").write_text(json.dumps(result,indent=2))
            s=result["stages"]
            tops=[a["latest_top"] for a in s]
            assert all(a["pixels"]["sequence_ok"] for a in s), "bad color or row geometry"
            assert all(a["toggles"]==a["expected_toggles"] for a in s), "toggle events mismatch"
            assert tops[0]==tops[1]==tops[2]==tops[6]==tops[7]==0 and tops[3]>0 and tops[4]>0 and tops[5]>tops[4],("scroll range progression",tops)
            assert s[0]["pixels"]["bands"]==s[2]["pixels"]["bands"]==s[7]["pixels"]["bands"],"initial/shrink/return scan differs"
            assert s[1]["pixels"]["bands"]==s[6]["pixels"]["bands"],"expanded top/return scan differs"
            assert s[0]["pixels"]["bands"]!=s[1]["pixels"]["bands"],"expanded height did not change actual pixels"
            assert s[0]["unique_rows_built"]<200 and 0<s[-1]["unique_rows_built"]<2000,"unbounded row construction"
            assert all(a["top_observation_count"]>0 for a in s),"missing top observations"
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
    (out/"native-scroll.json").write_text(json.dumps({"scope":"10000 stable-ID rows; live expansion adds 12px to rows i%6==1 or 4, at top and scrolled; actual X11 clicks/wheel, independent color bands, event order and return geometry; no exact anchor or performance parity claim","results":results},indent=2))
assert all(r["status"]=="pass" for r in results),"native scroll assertion failed"
