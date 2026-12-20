import ctypes as c, ctypes.wintypes as w, json, os, pathlib, subprocess, time, traceback
import psutil
from PIL import ImageGrab, ImageChops
import pyautogui as gui
out=pathlib.Path("evidence").resolve()
engine=os.environ["ENGINE"]
u=c.WinDLL("user32", use_last_error=True)
u.SetProcessDPIAware()
u.GetForegroundWindow.restype=w.HWND
u.GetWindowThreadProcessId.argtypes=[w.HWND,c.POINTER(w.DWORD)]
u.GetClientRect.argtypes=[w.HWND,c.POINTER(w.RECT)]
u.ClientToScreen.argtypes=[w.HWND,c.POINTER(w.POINT)]
u.IsWindowVisible.argtypes=[w.HWND]
u.IsIconic.argtypes=[w.HWND]
u.SetForegroundWindow.argtypes=[w.HWND]
u.ShowWindow.argtypes=[w.HWND,c.c_int]
u.GetWindowTextW.argtypes=[w.HWND,w.LPWSTR,c.c_int]
callback=c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
u.EnumWindows.argtypes=[callback,w.LPARAM]
def windows(pid):
    found=[]
    @callback
    def visit(h,l):
        owner=w.DWORD()
        u.GetWindowThreadProcessId(h,c.byref(owner))
        if owner.value==pid and u.IsWindowVisible(h) and not u.IsIconic(h):
            found.append(h)
        return True
    u.EnumWindows(visit,0)
    return found
def rect(h):
    r=w.RECT()
    if not u.GetClientRect(h,c.byref(r)): raise OSError("GetClientRect failed")
    p=w.POINT(0,0)
    if not u.ClientToScreen(h,c.byref(p)): raise OSError("ClientToScreen failed")
    return (p.x,p.y,p.x+r.right,p.y+r.bottom)
def focus(h):
    u.ShowWindow(h,9)
    u.SetForegroundWindow(h)
    time.sleep(.2)
    return u.GetForegroundWindow()==h
def capture(h,name):
    if u.GetForegroundWindow()!=h: raise RuntimeError("test window not foreground")
    box=rect(h)
    sw,sh=gui.size()
    if not (0<=box[0]<box[2]<=sw and 0<=box[1]<box[3]<=sh):
        raise RuntimeError("client outside primary screen: "+str((box,sw,sh)))
    im=ImageGrab.grab(bbox=box).convert("RGB")
    im.save(out/(name+".png"))
    return im
def delta(a,b):
    assert a.size==b.size, (a.size,b.size)
    return sum(max(p)>12 for p in ImageChops.difference(a,b).getdata())
result={"engine":engine,"status":"fail","scope":"hosted Windows desktop, different upstream example workloads, foreground screen capture, synthetic OS mouse/keyboard; no paired performance or physical GPU claim"}
proc=None
log=(out/"native.log").open("w")
try:
    executable=(out/"executable.txt").read_text().strip()
    start=time.monotonic()
    proc=subprocess.Popen([executable],stdout=log,stderr=subprocess.STDOUT)
    h=None
    errors=[]
    while time.monotonic()-start<60:
        if proc.poll() is not None: raise RuntimeError("app exited: "+str(proc.returncode))
        for candidate in windows(proc.pid):
            try:
                box=rect(candidate)
                if not (100<=box[2]-box[0]<=1200 and 100<=box[3]-box[1]<=800): continue
                if not focus(candidate): continue
                im=capture(candidate,"first-visible")
                colors=len(im.getcolors(im.width*im.height) or [])
                if colors>8:
                    h=candidate
                    result.update(first_nonuniform_window_observed_ms=(time.monotonic()-start)*1000, first_colors=colors, client_rect=box)
                    break
            except Exception as e: errors.append(repr(e))
        if h: break
        time.sleep(.1)
    result["window_capture_errors"]=errors[-20:]
    if not h: raise RuntimeError("no visible foreground nonuniform window for app PID; desktop/backend availability unverified")
    title=c.create_unicode_buffer(512)
    u.GetWindowTextW(h,title,512)
    result.update(window_title=title.value,window_handle=int(h),pid=proc.pid,screen_size=list(gui.size()))
    time.sleep(2)
    a=capture(h,"before")
    if engine=="rune":
        x0,y0,x1,y1=rect(h)
        gui.click((x0+x1)//2,(y0+y1)//2+20)
        time.sleep(2)
        b=capture(h,"after")
        gui.click()
        time.sleep(2)
        d=capture(h,"roundtrip")
        result.update(input="two Windows clicks on expected switch",first_click_changed_pixels=delta(a,b),second_click_changed_pixels=delta(b,d),roundtrip_changed_pixels=delta(a,d))
        assert delta(a,b)>60 and delta(b,d)>60 and delta(a,d)<delta(a,b)*.2,result
    else:
        gui.write("LABnative123",interval=.03)
        time.sleep(2)
        b=capture(h,"after")
        result.update(input="Windows typed ASCII; visual response only",changed_pixels=delta(a,b))
        assert delta(a,b)>150,result
    p=psutil.Process(proc.pid)
    samples=[]
    for i in range(11):
        cpu=p.cpu_times()
        samples.append({"monotonic":time.monotonic(),"cpu_seconds":cpu.user+cpu.system,"rss_bytes":p.memory_info().rss})
        (out/"idle.json").write_text(json.dumps(samples,indent=2))
        if i<10: time.sleep(1)
    assert proc.poll() is None
    result.update(idle_cpu_one_core_percent=100*(samples[-1]["cpu_seconds"]-samples[0]["cpu_seconds"])/(samples[-1]["monotonic"]-samples[0]["monotonic"]),status="pass")
except Exception as e:
    result["error"]=repr(e)
    traceback.print_exc()
    raise
finally:
    (out/"result.json").write_text(json.dumps(result,indent=2))
    if proc and proc.poll() is None:
        proc.terminate()
        try: proc.wait(timeout=5)
        except subprocess.TimeoutExpired: proc.kill();proc.wait()
    log.close()
