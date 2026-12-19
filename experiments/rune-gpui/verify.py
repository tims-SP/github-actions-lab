"""Pinned upstream capability execution + source audit. Not a paired performance ranking."""
import json, os, pathlib, subprocess, sys, time, re, platform, collections, shutil
HERE=pathlib.Path(__file__).resolve().parent
ROOT=pathlib.Path.cwd()
OUT=ROOT/"evidence"
OUT.mkdir(exist_ok=True)
PINS=json.loads((HERE/"pins.json").read_text())
engine, suite=sys.argv[1:]
pin=PINS[engine]
source=ROOT/"upstream"
rows=[]
def save():
    (OUT/"verification.json").write_text(json.dumps({"engine":engine,"suite":suite,"pin":pin,"runner":platform.platform(),"arch":platform.machine(),"results":rows},indent=2)+"\n")
def run(name,args,timeout=1800,cwd=None,env=None,level="upstream_test"):
    started=time.monotonic()
    with (OUT/(name+".log")).open("w",encoding="utf-8") as log:
        log.write(repr(args)+"\n");log.flush()
        try:
            p=subprocess.run(args,cwd=cwd or source,env={**os.environ,**(env or {})},stdout=log,stderr=subprocess.STDOUT,timeout=timeout)
            code=p.returncode
        except subprocess.TimeoutExpired:
            code=124
        except OSError as e:
            log.write(str(e));code=125
    rows.append(dict(name=name,status="pass" if code==0 else "failed",code=code,seconds=time.monotonic()-started,evidence_level=level));save()
    return code==0
def cargo(name,args,**kw):
    return run(name,["cargo","+"+PINS["rust"],*args],**kw)
def audit():
    # Lexical indicators only, not semantic counts. Keep per-file evidence and scope.
    prefix="rune" if engine=="rune" else "gpui"
    paths=[p for p in (source/"crates").glob(prefix+"*") if p.is_dir() and (p/"Cargo.toml").exists()]
    files=[]
    for crate in sorted(paths):
        for p in sorted((crate/"src").rglob("*.rs")):
            try:s=p.read_text(encoding="utf-8")
            except UnicodeError:continue
            files.append({"path":str(p.relative_to(source)),"lines":len(s.splitlines()),
             "unsafe_tokens":len(re.findall(r"\bunsafe\b",s)),
             "safety_comment_tokens":len(re.findall(r"//\s*SAFETY:",s)),
             "unwrap_tokens":len(re.findall(r"\.unwrap\s*\(",s)),
             "expect_tokens":len(re.findall(r"\.expect\s*\(",s)),
             "todo_tokens":len(re.findall(r"\b(?:todo!|unimplemented!)",s)),
             "test_attributes":len(re.findall(r"#\[(?:test|gpui::test)",s))})
    (OUT/"source-indicators.json").write_text(json.dumps({"scope":[str(p.relative_to(source)) for p in paths],"files":files,"caution":"lexical counts include comments, cfg and inline tests; not a quality score"},indent=2))
    cargo("metadata",["metadata","--locked","--no-deps","--format-version","1"],level="source_metadata")
    for name in ["README.md","AGENTS.md","PLAN.md","ARCHITECTURE.md","crates/gpui/README.md","crates/gpui/src/_ownership_and_data_flow.rs"]:
        p=source/name
        if p.is_file():shutil.copyfile(p,OUT/("doc-"+name.replace("/","-")))
    cargo("clippy",["clippy","--locked","-p","rune" if engine=="rune" else "gpui","--lib","--no-default-features",*(["--features","full-runtime,text-full,retained-paint"] if engine=="rune" else ["--features","test-support"]),"-j","2"],level="static_analysis")
def ios():
    run("rust-target",["rustup","target","add","--toolchain",PINS["rust"],"aarch64-apple-ios-sim","aarch64-apple-ios"],level="environment")
    # Both examples package via their documented public build entry. No claims of equal UI.
    if engine=="rune":
        ok=run("sim-package",["bash","scripts/ios-app","--target","sim","--release","--out",str(OUT/"app"),"--name","RuneHello"],level="simulator_build")
        app=OUT/"app/RuneHello.app"
        cargo("device-check",["check","--locked","--target","aarch64-apple-ios","-p","ios-hello","-j","2"],level="cross_compile")
    else:
        ok=run("sim-package",["bash","crates/gpui_ios/examples/ios/build-simulator.sh","--release"],level="simulator_build")
        app=source/"target/gpui-ios-example/GPUIIosExample.app"
        cargo("device-check",["check","--locked","--target","aarch64-apple-ios","-p","gpui_ios","-j","2"],level="cross_compile")
    if not ok:return
    import plistlib
    bundle=plistlib.loads((app/"Info.plist").read_bytes())["CFBundleIdentifier"]
    devs=json.loads(subprocess.check_output(["xcrun","simctl","list","devices","available","-j"],text=True))
    phones=[d for ds in devs["devices"].values() for d in ds if "iPhone" in d["name"] and d.get("isAvailable",True)]
    if not phones:
        rows.append(dict(name="simulator-launch",status="blocked",reason="no available iPhone simulator"));save();return
    dev=phones[0]["udid"]
    if phones[0]["state"]!="Booted":run("boot",["xcrun","simctl","boot",dev],level="environment")
    if run("bootstatus",["xcrun","simctl","bootstatus",dev,"-b"],timeout=300,level="environment") and run("install",["xcrun","simctl","install",dev,str(app)],level="simulator_install"):
        if run("launch",["xcrun","simctl","launch",dev,bundle],level="simulator_launch"):
            time.sleep(5);run("screenshot",["xcrun","simctl","io",dev,"screenshot",str(OUT/"simulator.png")],level="screenshot_unreviewed")
def main():
    source.mkdir(exist_ok=True)
    if not run("git-init",["git","init"],level="environment"):return
    if not run("git-fetch",["git","fetch","--depth=1",pin["repo"],pin["sha"]],level="environment"):return
    if not run("git-checkout",["git","checkout","--detach","FETCH_HEAD"],level="environment"):return
    assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=source,text=True).strip()==pin["sha"]
    if suite=="audit":audit()
    elif suite=="ios":ios()
    elif suite=="web":
        run("rust-target",["rustup","target","add","--toolchain",PINS["rust"],"wasm32-unknown-unknown"],level="environment")
        if engine=="rune":
            cargo("webgpu-check",["check-wasm"],level="cross_compile")
            cargo("webgl-check",["check-webgl","--release"],level="cross_compile")
            cargo("embed-wasm-check",["check","--locked","-p","rune-embed","--features","wasm","--target","wasm32-unknown-unknown"],level="cross_compile")
        else:
            cargo("web-check",["check","--locked","-p","gpui_web","--no-default-features","--target","wasm32-unknown-unknown"],level="cross_compile")
    elif suite=="android":
        if engine=="gpui":
            rows.append(dict(name="official-android-host",status="unsupported_at_pin",reason="No GPUI Android host crate; Cavetto has a separate patched integration which requires its own lane."));save()
        else:
            run("rust-target",["rustup","target","add","--toolchain",PINS["rust"],"x86_64-linux-android"],level="environment")
            run("apk-build",["bash","scripts/android-run.sh","--build-only","--abi","x86_64"],level="android_package")
    elif suite=="core":
        if engine=="rune":
            for name,packages in [("motion",["rune-motion"]),("text",["rune-text","rune-edit"]),("media",["rune-media-surface","rune-media-av"]),("embed",["rune-embed"]),("gpu",["rune-gpu","rune-present"])]:
                cargo(name,["test","--locked","--release","-j","2","--no-fail-fast",*[a for p in packages for a in ("-p",p)]],env={"RUST_BACKTRACE":"1"},level="upstream_test")
        else:
            cargo("gpui-lib",["test","--locked","--release","-j","2","-p","gpui","--lib","--features","test-support","--no-fail-fast"],level="upstream_test")
    elif suite=="render":
        if engine=="rune":
            cargo("integration",["test","--locked","--release","-j","2","-p","rune","--test","integration","--no-fail-fast"],level="upstream_test")
            cargo("public-api",["test","--locked","--release","-j","2","-p","rune","--test","public_api"],level="upstream_test")
            cargo("pixel",["test","--locked","--release","-j","2","-p","rune","--test","pixel_stability"],level="upstream_test")
            cargo("headless-perf",["run","--locked","--profile","perf","-j","2","-p","perf-bench","--","--runs","11","--out",str(OUT/"rune-upstream-perf.json")],level="unpaired_benchmark")
        else:
            cargo("primitives",["bench","--locked","-j","2","-p","gpui_platform","--features","bench-support","--bench","primitives","--","Primitives/scene/grid"],level="unpaired_benchmark")
    else:raise ValueError(suite)
    save()
if __name__=="__main__":
    try:main()
    except Exception as e:
        rows.append(dict(name="driver",status="failed",error=repr(e)));save()
    sys.exit(int(any(x["status"]=="failed" for x in rows) or not rows))
