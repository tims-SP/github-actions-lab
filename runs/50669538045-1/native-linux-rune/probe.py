import json, os, pathlib, subprocess, sys, time
import psutil
from PIL import Image, ImageChops
out = pathlib.Path(sys.argv[1])
engine = os.environ["ENGINE"]
executable = (out / "executable.txt").read_text().strip()
def cmd(*args):
    return subprocess.check_output(args, text=True, timeout=15).strip()
def visible():
    try:
        return set(cmd("xdotool", "search", "--onlyvisible", "--name", ".*").splitlines())
    except subprocess.CalledProcessError:
        return set()
def geometry(w):
    return dict(line.split("=", 1) for line in cmd("xdotool", "getwindowgeometry", "--shell", w).splitlines() if "=" in line)
def capture(w, name):
    p = out / (name + ".png")
    subprocess.run(["import", "-window", w, str(p)], check=True, timeout=15)
    with Image.open(p) as im:
        return im.convert("RGB")
def delta(a,b):
    if a.size != b.size:
        raise AssertionError(("window size changed", a.size,b.size))
    d = ImageChops.difference(a,b)
    return sum(max(rgb)>12 for rgb in d.getdata())
def colored(im):
    return len(im.getcolors(im.width*im.height) or [])
before_ids = visible()
log = (out / "native.log").open("w")
start = time.monotonic()
proc = subprocess.Popen([executable], stdout=log, stderr=subprocess.STDOUT)
result = {"engine": engine, "scope": "official different example workloads; actual X11 virtual display, software Vulkan; no paired performance, physical GPU, native Wayland or text-content oracle claim", "status":"fail"}
try:
    deadline = start+45
    window = None
    first = None
    while time.monotonic()<deadline:
        if proc.poll() is not None:
            raise RuntimeError("app exited before visible frame: "+str(proc.returncode))
        for w in sorted(visible()-before_ids):
            try:
                g = geometry(w)
                if not (100 <= int(g["WIDTH"]) <= 1200 and 100 <= int(g["HEIGHT"]) <= 800):
                    continue
                im = capture(w, "first-visible")
                if colored(im)>8:
                    window,first = w,im
                    break
            except (subprocess.SubprocessError, KeyError, OSError):
                continue
        if window:
            break
        time.sleep(.1)
    assert window is not None, "no nonuniform visible window within 45 seconds"
    result.update(window_id=window, geometry=geometry(window), first_nonuniform_window_observed_ms=(time.monotonic()-start)*1000, first_colors=colored(first))
    cmd("xdotool","windowfocus","--sync",window)
    time.sleep(2)
    a=capture(window,"before")
    if engine=="rune":
        # Official hello has one centered column: title, 16 px gap, 22 px switch.
        x,y=a.width//2,a.height//2+20
        cmd("xdotool","mousemove","--window",window,str(x),str(y),"click","1")
        time.sleep(2)
        b=capture(window,"after")
        cmd("xdotool","click","1")
        time.sleep(2)
        c=capture(window,"roundtrip")
        result.update(input="two real X11 clicks on expected switch", first_click_changed_pixels=delta(a,b), second_click_changed_pixels=delta(b,c), roundtrip_changed_pixels=delta(a,c))
        assert delta(a,b)>60 and delta(b,c)>60 and delta(a,c)<delta(a,b)*.2, result
    else:
        # Official input example focuses its text entity at startup; type through X11.
        cmd("xdotool","type","--clearmodifiers","--delay","30","LABnative123")
        time.sleep(2)
        b=capture(window,"after")
        result.update(input="X11 typed ASCII; visual response only", changed_pixels=delta(a,b))
        assert delta(a,b)>150, result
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
