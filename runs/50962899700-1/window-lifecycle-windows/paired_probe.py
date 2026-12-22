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
            result["stages"]=[]
            red=min(result["ready"],key=lambda r:sum(abs(a-b) for a,b in zip(r["center_rgb"],[255,0,0])))
            blue=min(result["ready"],key=lambda r:sum(abs(a-b) for a,b in zip(r["center_rgb"],[0,0,255])))
            handles={"A":red["handle"],"B":blue["handle"]}
            expected={"A":[255,0,0],"B":[0,0,255]}
            events=[]
            def check_events():
                got=[line.strip().split("LAB_EVENT ",1)[1] for line in (path/"native.log").read_text(encoding="utf8",errors="replace").splitlines() if "LAB_EVENT " in line]
                result["events"]=got
                assert got==events,(got,events)
            def observe(stage):
                rows={}
                for name,h in handles.items():
                    rows[name]=capture(h,path/(stage+"-"+name+".png"))
                result["stages"].append({"stage":stage,"windows":rows,"expected":dict(expected)})
                assert proc.poll() is None,"process exited"
                for name,row in rows.items():
                    assert tuple(row["capture_size"])==(480,440),(stage,name,row)
                    assert max(abs(a-b) for a,b in zip(row["center_rgb"],expected[name]))<=25,(stage,name,row,expected[name])
                check_events()
            def click(name,on,stage):
                h=handles[name]
                capture(h,path/(stage+"-before.png"))
                x1,y1,x2,y2=rect(h)
                assert u.GetForegroundWindow()==h,"click target not foreground"
                gui.click((x1+x2)//2,(y1+y2)//2)
                events.append(name+" "+str(on).lower())
                expected[name]=([0,255,0] if on else [255,0,0]) if name=="A" else ([255,255,0] if on else [0,0,255])
                time.sleep(.6)
                observe(stage)
            observe("baseline")
            click("A",True,"click-A-on")
            click("B",True,"click-B-on")
            click("A",False,"click-A-off")
            click("B",False,"click-B-off")
            u.PostMessageW.argtypes=[w.HWND,w.UINT,w.WPARAM,w.LPARAM]
            u.PostMessageW.restype=w.BOOL
            closed=handles["A"]
            assert u.PostMessageW(closed,0x0010,0,0),"WM_CLOSE failed"
            u.IsWindow.argtypes=[w.HWND]
            u.IsWindow.restype=w.BOOL
            deadline=time.monotonic()+10
            while u.IsWindow(closed) and time.monotonic()<deadline:
                time.sleep(.1)
            result["closed_A_destroyed"]=not bool(u.IsWindow(closed))
            assert result["closed_A_destroyed"],"A not destroyed after WM_CLOSE"
            del handles["A"]
            del expected["A"]
            observe("after-close-A")
            click("B",True,"survivor-B-on")
            click("B",False,"survivor-B-off")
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
order=["rune","gpui"]
results=[]
scope="One hosted Windows runner, same pinned R61 two-window fixture. Actual foreground mouse clicks, independent center pixel and event sequence assertions, normal WM_CLOSE destroys A; B must retain state and continue responding. No timing ranking, power, GPU or cross-app security claim."
for i,engine in enumerate(order):
    label="trial-"+str(i)
    row=trial(engine,label)
    results.append(row)
    (out/"paired.json").write_text(json.dumps({"scope":scope,"results":results},indent=2))
    print(engine,label,row["status"],row.get("error",""),flush=True)
    time.sleep(1)
assert all(r["status"]=="pass" for r in results),"one or more trials failed; see paired.json"
