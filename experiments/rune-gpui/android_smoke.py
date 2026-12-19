"""Pinned upstream Android app: real emulator install, launch, screenshot and switch input.
Not physical hardware performance, and not a paired benchmark."""
import json, pathlib, re, subprocess, sys, time, xml.etree.ElementTree as ET
HERE=pathlib.Path(__file__).resolve().parent
ROOT=pathlib.Path.cwd()
OUT=ROOT/"evidence"
OUT.mkdir(exist_ok=True)
SRC=ROOT/"android-upstream"
PIN=json.loads((HERE/"pins.json").read_text())["rune"]
APK=SRC/"target/android/android-hello/x86_64/android-hello-x86_64.apk"
def run(*args,cwd=ROOT,timeout=120):
    return subprocess.check_output(args,cwd=cwd,stderr=subprocess.STDOUT,timeout=timeout)
def write(name,data):
    (OUT/name).write_bytes(data)
def dump(name):
    run("adb","shell","uiautomator","dump","/sdcard/rune-test.xml")
    data=run("adb","shell","cat","/sdcard/rune-test.xml")
    write(name+".xml",data)
    return ET.fromstring(data)
def screenshot(name):
    data=run("adb","exec-out","screencap","-p")
    assert data[:8]==b"\x89PNG\r\n\x1a\n"
    write(name+".png",data)
def switch(root):
    for node in root.iter("node"):
        a=node.attrib
        if a.get("checkable")=="true" and ("lights" in (a.get("text","")+" "+a.get("content-desc","")).lower() or "switch" in a.get("class","").lower()):
            return a
    return None
def wait_switch(name,checked=None):
    last=None
    for i in range(15):
        try:
            last=switch(dump(name))
            if last is not None and (checked is None or last.get("checked")==checked):
                return last
        except (subprocess.SubprocessError,ET.ParseError):
            pass
        time.sleep(1)
    raise AssertionError(f"switch semantics not observable: expected checked={checked}, last={last}")
def main():
    phase=sys.argv[1]
    result={"phase":phase,"pin":PIN,"scope":"emulator only","status":"failed"}
    try:
        if phase=="build":
            SRC.mkdir(exist_ok=True)
            run("git","init",cwd=SRC)
            run("git","fetch","--depth=1",PIN["repo"],PIN["sha"],cwd=SRC,timeout=300)
            run("git","checkout","--detach","FETCH_HEAD",cwd=SRC)
            assert run("git","rev-parse","HEAD",cwd=SRC).decode().strip()==PIN["sha"]
            with (OUT/"apk-build.log").open("wb") as f:
                subprocess.run(["bash","scripts/android-run.sh","--build-only","--abi","x86_64"],cwd=SRC,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=2400)
            assert APK.is_file()
            result.update(apk_bytes=APK.stat().st_size,status="pass")
        elif phase=="run":
            manifest=ET.parse(SRC/"examples/android-hello/AndroidManifest.xml")
            app=manifest.getroot().attrib["package"]
            write("device.txt",run("adb","shell","getprop"))
            write("install.txt",run("adb","install","-r",str(APK)))
            run("adb","logcat","-c")
            run("adb","shell","input","keyevent","KEYCODE_WAKEUP")
            run("adb","shell","wm","dismiss-keyguard")
            t=time.monotonic()
            write("launch.txt",run("adb","shell","am","start","-W","-n",app+"/dev.rune.RuneActivity"))
            result["launch_wall_ms"]=(time.monotonic()-t)*1000
            time.sleep(3)
            write("activity-after-launch.txt",run("adb","shell","dumpsys","activity","activities"))
            write("pid-after-launch.txt",subprocess.run(["adb","shell","pidof",app],capture_output=True).stdout)
            write("logcat-after-launch.txt",run("adb","logcat","-d","-v","threadtime"))
            screenshot("before")
            before=wait_switch("before","false")
            coords=list(map(int,re.findall(r"\d+",before["bounds"])))
            assert len(coords)==4 and coords[2]>coords[0] and coords[3]>coords[1]
            x=(coords[0]+coords[2])//2;y=(coords[1]+coords[3])//2
            run("adb","shell","input","tap",str(x),str(y))
            after=wait_switch("after","true")
            screenshot("after")
            assert (OUT/"before.png").read_bytes()!=(OUT/"after.png").read_bytes()
            result.update(status="pass",before=before,after=after,tap=[x,y])
        else:raise ValueError(phase)
    except Exception as e:
        result["error"]=repr(e)
        raise
    finally:
        if phase=="run":
            try:write("logcat.txt",run("adb","logcat","-d","-v","threadtime"))
            except Exception:pass
        (OUT/(phase+".json")).write_text(json.dumps(result,indent=2)+"\n")
if __name__=="__main__":main()
