import ctypes as c, ctypes.wintypes as w, json, pathlib, subprocess, time, statistics
import psutil
from PIL import ImageGrab
import pyautogui as gui
out=pathlib.Path("evidence").resolve()
u=c.WinDLL("user32",use_last_error=True)
u.SetProcessDPIAware()
u.GetForegroundWindow.restype=w.HWND
u.GetWindowThreadProcessId.argtypes=[w.HWND,c.POINTER(w.DWORD)]
u.GetClientRect.argtypes=[w.HWND,c.POINTER(w.RECT)]
u.ClientToScreen.argtypes=[w.HWND,c.POINTER(w.POINT)]
u.IsWindowVisible.argtypes=[w.HWND]
u.IsIconic.argtypes=[w.HWND]
u.SetForegroundWindow.argtypes=[w.HWND]
u.ShowWindow.argtypes=[w.HWND,c.c_int]
cb=c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
u.EnumWindows.argtypes=[cb,w.LPARAM]
def windows(pid):
    found=[]
    @cb
    def visit(h,l):
        owner=w.DWORD()
        u.GetWindowThreadProcessId(h,c.byref(owner))
        if owner.value==pid and u.IsWindowVisible(h) and not u.IsIconic(h):
            found.append(h)
        return True
    u.EnumWindows(visit,0)
    return sorted(found)
def rect(h):
    r=w.RECT(); p=w.POINT(0,0)
    if not u.GetClientRect(h,c.byref(r)) or not u.ClientToScreen(h,c.byref(p)):
        raise OSError("client rect failed")
    return (p.x,p.y,p.x+r.right,p.y+r.bottom)
def capture(h,path):
    u.ShowWindow(h,9)
    u.SetForegroundWindow(h)
    time.sleep(.2)
    if u.GetForegroundWindow()!=h: raise RuntimeError("not foreground")
    box=rect(h); sw,sh=gui.size()
    if not (0<=box[0]<box[2]<=sw and 0<=box[1]<box[3]<=sh):
        raise RuntimeError("client outside primary screen: "+str(box))
    im=ImageGrab.grab(bbox=box).convert("RGB")
    im.save(path)
    x,y=im.width//2,im.height//2
    pixels=list(im.crop((x-5,y-5,x+6,y+6)).getdata())
    return {"handle":int(h),"client_rect":box,"capture_size":im.size,"center_rgb":[round(sum(p[i] for p in pixels)/len(pixels)) for i in range(3)]}
def valid(rows):
    return len(rows)==2 and all(any(max(abs(a-b) for a,b in zip(r["center_rgb"],e))<=25 for r in rows) for e in ([255,0,0],[0,0,255]))
def trial(engine,label):
    path=out/engine/label; path.mkdir()
    result={"engine":engine,"label":label,"status":"fail","samples":[],"errors":[],"window_observations":[]}
    proc=None
    try:
        with (path/"native.log").open("w",encoding="utf8") as log:
            t0=time.monotonic()
            proc=subprocess.Popen([(out/engine/"executable.txt").read_text().strip()],stdout=log,stderr=subprocess.STDOUT,cwd=path)
            p=psutil.Process(proc.pid)
            next_diag=0
            while time.monotonic()-t0<60:
                assert proc.poll() is None,("app exited",proc.returncode)
                hs=windows(proc.pid)
                candidates=[]
                for h in hs:
                    try:
                        b=rect(h)
                        if 200<=b[2]-b[0]<=1200 and 200<=b[3]-b[1]<=1000: candidates.append(h)
                    except OSError as e: result["errors"].append(repr(e))
                elapsed=time.monotonic()-t0
                if elapsed>=next_diag:
                    result["window_observations"].append({"elapsed_s":elapsed,"handles":hs,"candidates":candidates})
                    next_diag=elapsed+1
                if len(candidates)==2:
                    try:
                        rows=[capture(h,path/("ready-"+str(i)+".png")) for i,h in enumerate(candidates)]
                        if valid(rows):
                            result.update(ready_observed_ms=(time.monotonic()-t0)*1000,ready=rows)
                            break
                    except Exception as e: result["errors"].append(repr(e))
                time.sleep(.1)
            assert "ready" in result,"two PID-owned colored foreground clients not observed"
            # Standardize which colored window is foreground during idle.
            blue=min(result["ready"],key=lambda r:sum(abs(a-b) for a,b in zip(r["center_rgb"],[0,0,255])))
            u.SetForegroundWindow(blue["handle"])
            time.sleep(2)
            assert u.GetForegroundWindow()==blue["handle"],"blue window not foreground"
            start=time.monotonic()
            for i in range(21):
                time.sleep(max(0,start+i*.5-time.monotonic()))
                assert proc.poll() is None and u.GetForegroundWindow()==blue["handle"],"idle foreground lost"
                cpu=p.cpu_times()
                result["samples"].append({"t":time.monotonic(),"cpu_s":cpu.user+cpu.system,"rss_bytes":p.memory_info().rss,"threads":p.num_threads()})
            first,last=result["samples"][0],result["samples"][-1]
            result.update(idle_cpu_one_core_pct=100*(last["cpu_s"]-first["cpu_s"])/(last["t"]-first["t"]),idle_rss_median_bytes=statistics.median(s["rss_bytes"] for s in result["samples"]))
            assert set(candidates).issubset(windows(proc.pid)),"window identity changed"
            result["final"]=[capture(h,path/("final-"+str(i)+".png")) for i,h in enumerate(candidates)]
            assert valid(result["final"]),"final colors invalid"
            assert [r["capture_size"] for r in result["ready"]]==[r["capture_size"] for r in result["final"]],"client geometry changed"
            result["status"]="pass"
    except Exception as exc:
        result["error"]=repr(exc)
    finally:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try: proc.wait(timeout=5)
            except subprocess.TimeoutExpired: proc.kill();proc.wait()
        (path/"result.json").write_text(json.dumps(result,indent=2))
    return result
order=["rune","gpui"]+["rune","gpui","gpui","rune"]*3
results=[]
scope="One hosted Windows runner, same R60 two-window fixture, one excluded warmup each, ABBA x3, 10s process-only idle. Readiness includes forced foreground and screen capture; not first present or cold start. Record real client pixels; unequal client sizes prohibit fair resource ratio. No physical GPU, power or input claim."
for i,engine in enumerate(order):
    label=("warmup-" if i<2 else "trial-")+str(i)
    row=trial(engine,label)
    results.append(row)
    (out/"paired.json").write_text(json.dumps({"scope":scope,"results":results},indent=2))
    print(engine,label,row["status"],row.get("error",""),flush=True)
    time.sleep(1)
assert all(r["status"]=="pass" for r in results),"one or more trials failed; see paired.json"
