import json, os, pathlib, subprocess, sys, time
from PIL import Image
from Xlib import X, display, protocol
out=pathlib.Path(sys.argv[1])
engine=os.environ["ENGINE"]
def cmd(*args):
    return subprocess.check_output(args,text=True,timeout=15).strip()
def visible():
    try: return set(cmd("xdotool","search","--onlyvisible","--name",".*").splitlines())
    except subprocess.CalledProcessError: return set()
def geometry(w):
    return dict(s.split("=",1) for s in cmd("xdotool","getwindowgeometry","--shell",w).splitlines() if "=" in s)
def capture(w,name):
    p=out/(name+".png")
    subprocess.run(["import","-window",w,str(p)],check=True,timeout=15)
    with Image.open(p) as im:
        im=im.convert("RGB")
        # 11x11 center patch, robust to border and minor color rounding.
        x,y=im.width//2,im.height//2
        pix=list(im.crop((x-5,y-5,x+6,y+6)).getdata())
        return [round(sum(p[i] for p in pix)/len(pix)) for i in range(3)]
def match(actual,expected):
    return max(abs(a-b) for a,b in zip(actual,expected))<=25
expected={"A":[[255,0,0],[0,255,0]],"B":[[0,0,255],[255,255,0]]}
before=visible()
log=(out/"native.log").open("w")
proc=subprocess.Popen([(out/"executable.txt").read_text().strip()],stdout=log,stderr=subprocess.STDOUT)
result={"engine":engine,"status":"fail","scope":"same two-window color-toggle fixture, native X11 resize, stale-hit rejection, WM_DELETE_WINDOW and surviving input under Xvfb; software rendering or CPU fallback, no physical GPU, cross-process security or performance claim","observations":[]}
try:
    windows={}
    deadline=time.monotonic()+45
    while time.monotonic()<deadline:
        assert proc.poll() is None,("app exited",proc.returncode)
        candidates=[]
        for w in sorted(visible()-before):
            g=geometry(w)
            if 280<=int(g["WIDTH"])<=480 and 180<=int(g["HEIGHT"])<=360:
                candidates.append(w)
        if len(candidates)==2:
            for i,w in enumerate(candidates):
                cmd("xdotool","windowmove",w,str(80+480*i),"100")
            time.sleep(1)
            windows={}
            for i,w in enumerate(candidates):
                c=capture(w,"initial-"+str(i))
                for id in expected:
                    if match(c,expected[id][0]): windows[id]=w
            if len(windows)==2: break
        time.sleep(.25)
    assert len(windows)==2,("two distinct colored windows not found",windows)
    result["windows"]={id:{"id":w,"geometry":geometry(w)} for id,w in windows.items()}
    states={"A":0,"B":0}
    def check(label):
        actual={}
        for id,w in windows.items():
            assert w in visible(),("window disappeared",id)
            actual[id]=capture(w,label+"-"+id)
        result["observations"].append({"step":label,"actual":actual,"expected":{id:expected[id][states[id]] for id in states}})
        (out/"result.json").write_text(json.dumps(result,indent=2))
        assert all(match(actual[id],expected[id][states[id]]) for id in states),result["observations"][-1]
    check("baseline")
    # Black is invariant under linear/sRGB conversion; isolate hit testing.
    result["baseline_background"]={}
    for id in windows:
        with Image.open(out/("baseline-"+id+".png")) as im:
            rgb=list(im.convert("RGB").getpixel((20,20)))
        result["baseline_background"][id]=rgb
        assert max(rgb)<=3,("baseline background not black",id,rgb)
    for i,id in enumerate(["A","B","A","B"]):
        w=windows[id]
        g=geometry(w)
        cmd("xdotool","windowfocus","--sync",w)
        cmd("xdotool","mousemove","--window",w,str(int(g["WIDTH"])//2),str(int(g["HEIGHT"])//2),"click","1")
        time.sleep(2)
        states[id]^=1
        check("click-"+str(i)+"-"+id)
    log.flush()
    events=[l.strip() for l in (out/"native.log").read_text(errors="replace").splitlines() if l.startswith("LAB_EVENT ")]
    result["events"]=events
    assert events==["LAB_EVENT A true","LAB_EVENT B true","LAB_EVENT A false","LAB_EVENT B false"],events
    assert proc.poll() is None
    # Resize each live window, test that hit testing follows layout, and
    # verify the other window retains its geometry, state and input isolation.
    result["resize"]=[]
    event_prefix=events.copy()
    for id, width, height in [("A",460,340),("B",600,400)]:
        w=windows[id]
        other="B" if id=="A" else "A"
        old=geometry(w)
        other_old=geometry(windows[other])
        ox,oy=int(old["WIDTH"])//2,int(old["HEIGHT"])//2
        cmd("xdotool","windowsize","--sync",w,str(width),str(height))
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            g=geometry(w)
            if (int(g["WIDTH"]),int(g["HEIGHT"]))==(width,height): break
            time.sleep(.1)
        g=geometry(w)
        assert (int(g["WIDTH"]),int(g["HEIGHT"]))==(width,height),g
        assert geometry(windows[other])==other_old,("other geometry changed",other)
        time.sleep(2)
        check("resize-"+id)
        p=out/("resize-"+id+"-"+id+".png")
        with Image.open(p) as im:
            im=im.convert("RGB")
            assert im.size==(width,height),im.size
            old_rgb=list(im.getpixel((ox,oy)))
        record={"id":id,"old":old,"new":g,"old_center":[ox,oy],"old_center_rgb":old_rgb}
        result["resize"].append(record)
        assert max(old_rgb)<=3,("stale center not black",id,old_rgb)
        cmd("xdotool","windowfocus","--sync",w)
        cmd("xdotool","mousemove","--window",w,str(ox),str(oy),"click","1")
        time.sleep(2)
        check("stale-hit-"+id)
        log.flush()
        observed=[l.strip() for l in (out/"native.log").read_text(errors="replace").splitlines() if l.startswith("LAB_EVENT ")]
        assert observed==event_prefix,("stale click generated event",observed,event_prefix)
        record["stale_hit_rejected"]=True
        for i in range(2):
            cmd("xdotool","mousemove","--window",w,str(width//2),str(height//2),"click","1")
            time.sleep(2)
            states[id]^=1
            check("resized-hit-"+id+"-"+str(i))
            event_prefix.append("LAB_EVENT "+id+" "+("true" if states[id] else "false"))
            log.flush()
            observed=[l.strip() for l in (out/"native.log").read_text(errors="replace").splitlines() if l.startswith("LAB_EVENT ")]
            assert observed==event_prefix,(observed,event_prefix)
        record["new_center_hits"]=2
        assert geometry(windows[other])==other_old
    result["events"]=event_prefix
    # Send a normal window-manager close request, never kill the X client.
    d=display.Display()
    try:
        protocols=d.intern_atom("WM_PROTOCOLS")
        delete=d.intern_atom("WM_DELETE_WINDOW")
        wa=d.create_resource_object("window",int(windows["A"]))
        advertised=wa.get_wm_protocols() or []
        result["wm_delete_advertised"]=delete in advertised
        assert delete in advertised, "A did not advertise WM_DELETE_WINDOW"
        wa.send_event(protocol.event.ClientMessage(window=wa,client_type=protocols,data=(32,[delete,X.CurrentTime,0,0,0])),event_mask=X.NoEventMask)
        d.sync()
    finally:
        d.close()
    deadline=time.monotonic()+10
    while windows["A"] in visible() and time.monotonic()<deadline:
        assert proc.poll() is None,("process exited closing A",proc.returncode)
        time.sleep(.1)
    result["closed_A_not_visible"]=windows["A"] not in visible()
    assert result["closed_A_not_visible"],"A remained visible after close request"
    assert proc.poll() is None,("process exited closing A",proc.returncode)
    del windows["A"]
    del states["A"]
    check("after-close-A")
    w=windows["B"]
    g=geometry(w)
    for i in range(2):
        cmd("xdotool","windowfocus","--sync",w)
        cmd("xdotool","mousemove","--window",w,str(int(g["WIDTH"])//2),str(int(g["HEIGHT"])//2),"click","1")
        time.sleep(2)
        states["B"]^=1
        check("surviving-B-"+str(i))
        assert proc.poll() is None
    log.flush()
    events=[l.strip() for l in (out/"native.log").read_text(errors="replace").splitlines() if l.startswith("LAB_EVENT ")]
    result["events"]=events
    assert events==event_prefix+["LAB_EVENT B true","LAB_EVENT B false"],events
    result["status"]="pass"
except Exception as e:
    result["error"]=repr(e)
    raise
finally:
    (out/"result.json").write_text(json.dumps(result,indent=2))
    if proc.poll() is None:
        proc.terminate()
        try: proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill(); proc.wait()
    log.close()
