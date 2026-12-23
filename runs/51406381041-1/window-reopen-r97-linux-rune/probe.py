import json, os, pathlib, subprocess, sys, time
import psutil
from PIL import Image
from Xlib import X, display, protocol
out=pathlib.Path(sys.argv[1])
engine=os.environ["ENGINE"]
mode=os.environ["LAB_PACING"]
assert mode in ("no_checkpoint","checkpoint")
started=time.monotonic()
def cmd(*args):
    return subprocess.check_output(args,text=True,timeout=15).strip()
def visible():
    try: return set(cmd("xdotool","search","--onlyvisible","--name",".*").splitlines())
    except subprocess.CalledProcessError: return set()
def geometry(w):
    return dict(s.split("=",1) for s in cmd("xdotool","getwindowgeometry","--shell",w).splitlines() if "=" in s)
def capture(w,label):
    p=out/(label+".png")
    subprocess.run(["import","-window",w,str(p)],check=True,timeout=15)
    with Image.open(p) as im:
        im=im.convert("RGB")
        x,y=im.width//2,im.height//2
        pix=list(im.crop((x-5,y-5,x+6,y+6)).getdata())
        return [round(sum(p[i] for p in pix)/len(pix)) for i in range(3)]
def match(a,b): return max(abs(x-y) for x,y in zip(a,b))<=25
red,green,blue,yellow=[255,0,0],[0,255,0],[0,0,255],[255,255,0]
before=visible()
log=(out/"native.log").open("w")
proc=subprocess.Popen([(out/"executable.txt").read_text().strip()],stdout=log,stderr=subprocess.STDOUT)
p=psutil.Process(proc.pid)
result={"engine":engine,"status":"fail","scope":"12 sequential WM close/reopen cycles per fresh native X11 process, same runner ABBA pacing comparison; public API fixture and identical assertions; no physical GPU or leak verdict","pacing":mode,"cycles":[],"observations":[],"idle_checkpoints":[]}
def save(): (out/"result.json").write_text(json.dumps(result,indent=2))
def wait(fn,label,timeout=20):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        assert proc.poll() is None,("app exited",proc.returncode)
        v=fn()
        if v: return v
        time.sleep(.15)
    raise AssertionError(("timeout",label))
def candidates():
    found=[]
    for w in sorted(visible()-before):
        g=geometry(w)
        if 280<=int(g["WIDTH"])<=480 and 180<=int(g["HEIGHT"])<=360: found.append(w)
    return found
def move(w,x):
    cmd("xdotool","windowmove",w,str(x),"100")
def check(w,expected,label):
    def f():
        if w not in visible(): return False
        c=capture(w,label)
        return c if match(c,expected) else False
    c=wait(f,label)
    result["observations"].append({"label":label,"window":w,"actual":c,"expected":expected})
    save()
def click(w):
    g=geometry(w)
    cmd("xdotool","windowfocus","--sync",w)
    cmd("xdotool","mousemove","--window",w,str(int(g["WIDTH"])//2),str(int(g["HEIGHT"])//2),"click","1")
def close(w):
    d=display.Display()
    try:
        protocols=d.intern_atom("WM_PROTOCOLS")
        delete=d.intern_atom("WM_DELETE_WINDOW")
        wa=d.create_resource_object("window",int(w))
        assert delete in (wa.get_wm_protocols() or []),"WM_DELETE_WINDOW not advertised"
        wa.send_event(protocol.event.ClientMessage(window=wa,client_type=protocols,data=(32,[delete,X.CurrentTime,0,0,0])),event_mask=X.NoEventMask)
        d.sync()
    finally: d.close()
    wait(lambda:w not in visible(),"closed A")
def resource():
    time.sleep(.5)
    m=p.memory_full_info()
    return {"rss_bytes":m.rss,"pss_bytes":m.pss,"uss_bytes":m.uss,"threads":p.num_threads(),"fds":p.num_fds(),"elapsed_s":time.monotonic()-started}
def events():
    log.flush()
    return [l.strip() for l in (out/"native.log").read_text(errors="replace").splitlines() if l.startswith(("LAB_EVENT ","LAB_OPEN "))]
try:
    def initial():
        ws=candidates()
        if len(ws)!=2:return False
        for i,w in enumerate(ws):move(w,80+480*i)
        cs=[capture(w,"initial-"+str(i)) for i,w in enumerate(ws)]
        a=[w for w,c in zip(ws,cs) if match(c,red)]
        b=[w for w,c in zip(ws,cs) if match(c,blue)]
        return (a[0],b[0]) if len(a)==len(b)==1 else False
    a,b=wait(initial,"initial distinct A/B",45)
    move(a,80);move(b,560)
    check(a,red,"initial-A");check(b,blue,"initial-B")
    result["baseline_resources"]=resource()
    def idle_checkpoint(label, seconds):
        time.sleep(seconds)
        assert proc.poll() is None,("app exited during idle",proc.returncode)
        result["idle_checkpoints"].append({"label":label,"seconds":seconds,"resources":resource()})
        save()
    expected=[]
    for i in range(12):
        old=a
        close(old)
        check(b,blue,f"{i}-closed-B")
        assert set(candidates())=={b},("unexpected windows after close",candidates())
        closed=resource()
        if mode=="checkpoint" and i in (0,5,11):
            idle_checkpoint(f"{i}-closed-idle",5)
        click(b)
        expected+=["LAB_EVENT B true","LAB_OPEN A"]
        def reopened():
            ws=[w for w in candidates() if w!=b]
            return ws[0] if len(ws)==1 else False
        a=wait(reopened,f"{i}-new-A")
        move(a,80)
        check(a,red,f"{i}-fresh-A")
        check(b,yellow,f"{i}-open-B")
        assert set(candidates())=={a,b},("unexpected window count",candidates())
        click(a)
        expected.append("LAB_EVENT A true")
        check(a,green,f"{i}-clicked-A")
        check(b,yellow,f"{i}-A-isolation-B")
        click(b)
        expected.append("LAB_EVENT B false")
        check(b,blue,f"{i}-reset-B")
        check(a,green,f"{i}-B-isolation-A")
        actual=events()
        assert actual==expected,(actual,expected)
        result["cycles"].append({"index":i,"closed_id":old,"reopened_id":a,"B_id":b,"closed_resources":closed,"reopened_resources":resource(),"events":actual})
        save()
    close(a)
    check(b,blue,"final-B")
    assert set(candidates())=={b}
    result["final_closed_resources"]=resource()
    idle_checkpoint("final-closed-idle",30)
    check(b,blue,"final-idle-B")
    result["status"]="pass"
except Exception as e:
    result["error"]=repr(e)
    raise
finally:
    save()
    if proc.poll() is None:
        proc.terminate()
        try: proc.wait(timeout=5)
        except subprocess.TimeoutExpired: proc.kill();proc.wait()
    log.close()
