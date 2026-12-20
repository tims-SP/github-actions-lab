import json, os, pathlib, subprocess, sys, time
import psutil, Quartz as Q
from AppKit import NSRunningApplication
from PIL import Image, ImageChops
out = pathlib.Path(sys.argv[1])
engine = os.environ["ENGINE"]
executable = (out/"executable.txt").read_text().strip()
def windows(pid):
    rows = Q.CGWindowListCopyWindowInfo(Q.kCGWindowListOptionOnScreenOnly | Q.kCGWindowListExcludeDesktopElements, Q.kCGNullWindowID) or []
    return [w for w in rows if int(w.get("kCGWindowOwnerPID",-1)) == pid and int(w.get("kCGWindowLayer",-1)) == 0 and w["kCGWindowBounds"]["Width"] >= 100 and w["kCGWindowBounds"]["Height"] >= 100]
def capture(w, name):
    p = out/(name+".png")
    subprocess.run(["screencapture","-x","-o","-l",str(w["kCGWindowNumber"]),str(p)], check=True, timeout=15)
    with Image.open(p) as im:
        return im.convert("RGB")
def colors(im):
    return len(im.getcolors(im.width*im.height) or [])
def delta(a,b):
    assert a.size == b.size, (a.size,b.size)
    return sum(max(px)>12 for px in ImageChops.difference(a,b).getdata())
def click(x,y):
    for kind in (Q.kCGEventLeftMouseDown,Q.kCGEventLeftMouseUp):
        ev=Q.CGEventCreateMouseEvent(None,kind,(x,y),Q.kCGMouseButtonLeft)
        assert ev is not None
        Q.CGEventPost(Q.kCGHIDEventTap,ev)
        time.sleep(.1)
def type_ascii():
    # ANSI keyboard positions for "labnative"; visual response only.
    for key in (37,0,11,45,0,17,34,9,14):
        for down in (True,False):
            ev=Q.CGEventCreateKeyboardEvent(None,key,down)
            assert ev is not None
            Q.CGEventPost(Q.kCGHIDEventTap,ev)
        time.sleep(.08)
log=(out/"native.log").open("w")
result={"engine":engine,"status":"fail","scope":"hosted macOS desktop, different official examples, Quartz synthetic OS input, screen capture; no paired performance, physical GPU or exact text-content claim"}
start=time.monotonic()
proc=subprocess.Popen([executable],stdout=log,stderr=subprocess.STDOUT)
try:
    w=None
    errors=[]
    result["capture_errors"]=errors
    while time.monotonic()-start<60:
        assert proc.poll() is None, ("app exited",proc.returncode)
        for candidate in windows(proc.pid):
            try:
                im=capture(candidate,"first-visible")
                if colors(im)>8:
                    w=candidate
                    break
            except (subprocess.SubprocessError,OSError) as e:
                errors.append(repr(e))
        if w is not None:
            break
        time.sleep(.15)
    assert w is not None,"no visible nonuniform PID-owned window within 60 seconds"
    bounds=dict(w["kCGWindowBounds"])
    result.update(window_id=int(w["kCGWindowNumber"]),bounds=bounds,first_nonuniform_window_observed_ms=(time.monotonic()-start)*1000,first_colors=colors(im))
    app=NSRunningApplication.runningApplicationWithProcessIdentifier_(proc.pid)
    assert app is not None,"no NSRunningApplication"
    result["activate_return"]=bool(app.activateWithOptions_(1<<1))
    time.sleep(2)
    result["is_active"]=bool(app.isActive())
    assert result["is_active"],"app did not become active"
    a=capture(w,"before")
    if engine=="rune":
        x=bounds["X"]+bounds["Width"]/2
        y=bounds["Y"]+bounds["Height"]/2+20
        result["click_point"]=[x,y]
        click(x,y)
        time.sleep(2)
        b=capture(w,"after")
        click(x,y)
        time.sleep(2)
        c=capture(w,"roundtrip")
        d1,d2,d3=delta(a,b),delta(b,c),delta(a,c)
        result.update(first_click_changed_pixels=d1,second_click_changed_pixels=d2,roundtrip_changed_pixels=d3)
        assert d1>60 and d2>60 and d3<d1*.2,result
    else:
        type_ascii()
        time.sleep(2)
        b=capture(w,"after")
        result["changed_pixels"]=delta(a,b)
        assert result["changed_pixels"]>150,result
    assert proc.poll() is None
    p=psutil.Process(proc.pid)
    samples=[]
    for _ in range(11):
        cpu=p.cpu_times()
        samples.append({"monotonic":time.monotonic(),"cpu_seconds":cpu.user+cpu.system,"rss_bytes":p.memory_info().rss})
        (out/"idle.json").write_text(json.dumps(samples,indent=2))
        if len(samples)<11:
            time.sleep(1)
    result["idle_cpu_one_core_percent"]=100*(samples[-1]["cpu_seconds"]-samples[0]["cpu_seconds"])/(samples[-1]["monotonic"]-samples[0]["monotonic"])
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
            proc.kill()
            proc.wait()
    log.close()
