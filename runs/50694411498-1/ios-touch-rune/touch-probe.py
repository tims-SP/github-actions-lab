import ast, json, os, pathlib, subprocess, time
from PIL import Image, ImageChops
out = pathlib.Path("evidence").resolve()
engine = os.environ["ENGINE"]
result = {"engine":engine,"status":"failed","stage":"environment","scope":"iPhone 16 Pro simulator, coordinate HID taps and localized pixel checks; distinct official apps; no exact text, physical GPU or paired performance claim"}
def run(name, args, optional=False):
    p = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    (out/(name+".log")).write_bytes(p.stdout)
    if not optional:
        p.check_returncode()
    return p.stdout
def capture(name):
    path=out/(name+".png")
    run(name+"-capture",["xcrun","simctl","io",dev,"screenshot",str(path)])
    im=Image.open(path).convert("RGB")
    assert im.size==(1206,2622), ("unexpected framebuffer",im.size)
    return im
def crop(im, rect):
    w,h=im.size
    return im.crop(tuple(round(v*(w if i%2==0 else h)) for i,v in enumerate(rect)))
def delta(a,b,rect):
    d=ImageChops.difference(crop(a,rect),crop(b,rect))
    return sum(max(px)>12 for px in d.getdata())
def tap(n,x,y):
    run("tap-"+str(n),["idb","ui","tap","--udid",dev,str(x),str(y)])
    time.sleep(2)
try:
    rows=json.loads((out/"verification.json").read_text())["results"]
    assert any(x["name"]=="launch" and x["status"]=="pass" for x in rows)
    assert any(x["name"]=="screenshot" and x["status"]=="pass" for x in rows)
    cmd=ast.literal_eval((out/"launch.log").read_text().splitlines()[0])
    dev,bundle=cmd[-2:]
    devices=json.loads(run("touch-devices",["xcrun","simctl","list","devices","booted","-j"]))
    match=[d for group in devices["devices"].values() for d in group if d["udid"]==dev]
    assert len(match)==1 and match[0]["name"]=="iPhone 16 Pro", match
    result.update(device=match[0],bundle=bundle,points=[402,874])
    run("appearance",["xcrun","simctl","ui",dev,"appearance","light"])
    run("terminate",["xcrun","simctl","terminate",dev,bundle],optional=True)
    start=time.monotonic()
    run("touch-launch",["xcrun","simctl","launch",dev,bundle])
    result["launch_command_ms"]=(time.monotonic()-start)*1000
    time.sleep(5)
    a=capture("touch-before")
    time.sleep(1)
    b=capture("touch-baseline")
    region=(.33,.40,.67,.56)
    button=(.44,.502,.56,.537) if engine=="rune" else (.36,.48,.64,.55)
    assert len(crop(b,button).getcolors(1206*2622))>15
    result["baseline_changed_pixels"]=delta(a,b,region)
    assert result["baseline_changed_pixels"]<=50,result
    result["stage"]="hid_setup"
    run("idb-target",["idb","describe","--udid",dev,"--json"])
    run("ax-before",["idb","ui","describe-all","--udid",dev,"--json"],optional=True)
    result["stage"]="input"
    x=201;y=454 if engine=="rune" else 448
    result["tap_points"]=[x,y]
    tap(1,x,y)
    c=capture("touch-after-1")
    run("ax-after-1",["idb","ui","describe-all","--udid",dev,"--json"],optional=True)
    tap(2,x,y)
    d=capture("touch-after-2")
    result.update(first_changed_pixels=delta(b,c,region),second_changed_pixels=delta(c,d,region),first_button_changed_pixels=delta(b,c,button),second_button_changed_pixels=delta(c,d,button),roundtrip_button_changed_pixels=delta(b,d,button))
    assert result["first_button_changed_pixels"]>50 and result["second_button_changed_pixels"]>50,result
    if engine=="rune":
        assert result["roundtrip_button_changed_pixels"]<=50,result
    else:
        assert result["roundtrip_button_changed_pixels"]>50,result
    result["status"]="pass"
    result["stage"]="complete"
except Exception as e:
    result["error"]=repr(e)
    raise
finally:
    (out/"touch-result.json").write_text(json.dumps(result,indent=2)+"\n")
