import json, os, pathlib, subprocess
out=pathlib.Path("evidence").resolve()
out.mkdir(exist_ok=True)
pins=json.loads(pathlib.Path("experiments/rune-gpui/pins.json").read_text())
engine=os.environ["ENGINE"]
p=pins[engine]
(out/"pins.json").write_text(json.dumps(pins,indent=2))
def run(*args,cwd=None):
    subprocess.run(args,cwd=cwd,check=True)
run("rustup","toolchain","install",pins["rust"],"--profile","minimal")
os.environ["RUSTUP_TOOLCHAIN"]=pins["rust"]
(out/"rustc.txt").write_text(subprocess.check_output(["rustc","-Vv"],text=True))
run("git","init","upstream")
run("git","-C","upstream","fetch","--depth=1",p["repo"],p["sha"])
run("git","-C","upstream","checkout","--detach","FETCH_HEAD")
assert subprocess.check_output(["git","-C","upstream","rev-parse","HEAD"],text=True).strip()==p["sha"]
args=["cargo","build","--locked","--release"]+(["-p","hello"] if engine=="rune" else ["-p","gpui","--example","input"])
with (out/"build.log").open("w",encoding="utf8") as log:
    proc=subprocess.Popen(args,cwd="upstream",stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf8",errors="replace")
    for line in proc.stdout:
        print(line,end="")
        log.write(line)
    assert proc.wait()==0,"cargo build failed"
exe=pathlib.Path("upstream/target/release")/("hello.exe" if engine=="rune" else "examples/input.exe")
assert exe.is_file(),str(exe)
(out/"executable.txt").write_text(str(exe.resolve()))
(out/"Cargo.lock").write_bytes(pathlib.Path("upstream/Cargo.lock").read_bytes())
