"""Run pinned engines in interleaved fresh processes. No native/GPU claims."""
import csv
import json
import os
from pathlib import Path
import platform
import shutil
import statistics
import subprocess
import sys
import time
import psutil

HERE = Path(__file__).resolve().parent
OUT = Path("evidence").resolve()
WORK = Path("engine-work").resolve()
OUT.mkdir(exist_ok=True)
WORK.mkdir(exist_ok=True)
PINS = json.loads((HERE / "pins.json").read_text())
QUEUE = json.loads((HERE / "queue.json").read_text())
ENGINES = ("gpui", "rune")
PROFILE = """[profile.release]
opt-level=3
lto=false
codegen-units=16
debug=false
incremental=false
"""
def write(name, obj):
    (OUT / name).write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")

def command(cmd, cwd, logfile):
    with (OUT / logfile).open("a", encoding="utf-8") as f:
        f.write("\n$ " + repr(cmd) + "\n")
        f.flush()
        subprocess.run(cmd, cwd=cwd, stdout=f, stderr=subprocess.STDOUT, check=True)

def build(engine):
    pin = PINS[engine]
    source = WORK / engine
    fixture = WORK / (engine+"-fixture")
    source.mkdir(exist_ok=True)
    fixture.mkdir(exist_ok=True)
    (fixture/"src").mkdir(exist_ok=True)
    log = engine+"-build.log"
    command(["git","init"], source, log)
    command(["git","fetch","--depth=1",pin["repo"],pin["sha"]],source,log)
    command(["git","checkout","--detach","FETCH_HEAD"],source,log)
    assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=source,text=True).strip() == pin["sha"]
    dep = 'gpui={path="../gpui/crates/gpui",default-features=false,features=["test-support"]}' if engine=="gpui" else 'rune={path="../rune/crates/rune",default-features=false,features=["full-runtime","text-full","retained-paint"]}'
    (fixture/"Cargo.toml").write_text('[package]\nname="paired-'+engine+'"\nversion="0.1.0"\nedition="2024"\n[dependencies]\n'+dep+'\n'+PROFILE,encoding="utf-8")
    shutil.copyfile(HERE/(engine+".rs"),fixture/"src/main.rs")
    if (source/"Cargo.lock").exists():
        shutil.copyfile(source/"Cargo.lock",fixture/"Cargo.lock")
    t=time.monotonic()
    command(["cargo","+"+PINS["rust"],"build","--release","-j","2"],fixture,log)
    shutil.copyfile(fixture/"Cargo.lock",OUT/(engine+"-Cargo.lock"))
    binary=fixture/"target"/"release"/("paired-"+engine+(".exe" if os.name=="nt" else ""))
    assert binary.is_file()
    return binary, {"status":"built","build_s":time.monotonic()-t,"binary_bytes":binary.stat().st_size}

def execute(binary,engine,n,mode,repetition,runs):
    log=OUT/f"{engine}-{n}-{mode}-{repetition}.jsonl"
    err=log.with_suffix(".stderr")
    started=time.monotonic()
    peak=0
    with log.open("w") as out, err.open("w") as e:
        p=psutil.Popen([str(binary),str(n),mode,str(runs)],stdout=out,stderr=e)
        while p.poll() is None:
            try: peak=max(peak,p.memory_info().rss)
            except (psutil.NoSuchProcess,psutil.AccessDenied): pass
            if time.monotonic()-started>600:
                p.kill()
                p.wait()
                raise TimeoutError("600s process deadline")
            time.sleep(.005)
        if p.returncode: raise RuntimeError(f"exit {p.returncode}")
    data=[json.loads(line) for line in log.read_text().splitlines() if line.startswith("{")]
    frames=[x["frame_ms"] for x in data if "frame_ms" in x]
    summary=[x for x in data if "init_ms" in x]
    assert len(frames)==runs and len(summary)==1 and summary[0]["nodes"]==n
    assert summary[0]["primitives"]>=n and all(0<=v<180000 for v in frames)
    return {"status":"pass","engine":engine,"n":n,"mode":mode,"repetition":repetition,
            "frames_ms":frames,"sampled_peak_rss_bytes":peak or None,
            "init_ms":summary[0]["init_ms"],"primitives":summary[0]["primitives"],
            "process_wall_s":time.monotonic()-started}

def quantile(vals,q):
    return sorted(vals)[max(0,min(len(vals)-1,__import__("math").ceil(q*len(vals))-1))]

def main():
    meta={"platform":platform.platform(),"machine":platform.machine(),"processor":platform.processor(),
          "cpu_count":os.cpu_count(),"memory_bytes":psutil.virtual_memory().total,
          "runner_os":os.getenv("RUNNER_OS"),"runner_arch":os.getenv("RUNNER_ARCH"),
          "image_os":os.getenv("ImageOS"),"image_version":os.getenv("ImageVersion"),
          "lab_sha":os.getenv("GITHUB_SHA"),"run_id":os.getenv("GITHUB_RUN_ID"),
          "pins":PINS,"scope":"headless CPU frame generation; no GPU, native startup, input latency or physical-device claims"}
    write("environment.json",meta)
    shutil.copyfile(HERE/"evaluation.md",OUT/"evaluation.md")
    build_status={}
    binaries={}
    for engine in ENGINES:
        try: binaries[engine],build_status[engine]=build(engine)
        except Exception as e: build_status[engine]={"status":"failed","error":str(e)}
        write("build.json",build_status)
    rows=[]
    pairs=[]
    for n in (1000,10000,100000):
        for mode in ("single","1","5","10","25","50","all"):
            results={}
            runs=21 if n<100000 else 3
            for repetition in range(3):
                for engine in (ENGINES if repetition%2==0 else ENGINES[::-1]):
                    try:
                        if engine not in binaries: raise RuntimeError("build failed")
                        row=execute(binaries[engine],engine,n,mode,repetition,runs)
                    except Exception as e:
                        row={"status":"failed","engine":engine,"n":n,"mode":mode,"repetition":repetition,"error":str(e)}
                    rows.append(row)
                    results[engine,repetition]=row
                    write("samples.json",rows)
            for repetition in range(3):
                a,b=(results[e,repetition] for e in ENGINES)
                pair={"n":n,"mode":mode,"repetition":repetition}
                if a["status"]==b["status"]=="pass":
                    pair.update(status="pass",gpui_p50_ms=statistics.median(a["frames_ms"]),rune_p50_ms=statistics.median(b["frames_ms"]))
                    pair["rune_over_gpui"]=pair["rune_p50_ms"]/pair["gpui_p50_ms"] if pair["gpui_p50_ms"]>0 else None
                else: pair.update(status="failed",gpui=a["status"],rune=b["status"])
                pairs.append(pair)
            write("pairs.json",pairs)
    fields=["engine","n","mode","repetition","count","p50_ms","p95_ms","p99_ms","init_ms","sampled_peak_rss_bytes","primitives"]
    with (OUT/"summary.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for x in rows:
            if x["status"]!="pass": continue
            v=x["frames_ms"]
            w.writerow({**{k:x[k] for k in ("engine","n","mode","repetition","init_ms","sampled_peak_rss_bytes","primitives")},
                        "count":len(v),"p50_ms":statistics.median(v),"p95_ms":quantile(v,.95),"p99_ms":quantile(v,.99)})
    completed=sum(p["status"]=="pass" for p in pairs)
    failed=len(pairs)-completed
    report=["# Paired headless grid benchmark",f"Pairs: {completed}/{len(pairs)} passed.",
            "CPU-only; counts are draw-list correctness smoke checks, not pixel equality. GPUI forced redraw vs Rune invalidate/frame.",
            "P99 with 3/21 samples is a coarse estimate; do not rank GPU or real mobile performance from these results.",
            "", "| Nodes | Update | Pair | GPUI p50 ms | Rune p50 ms | Rune/GPUI |", "|---:|---|---:|---:|---:|---:|"]
    for p in pairs:
        if p["status"]=="pass": report.append(f"| {p['n']} | {p['mode']} | {p['repetition']} | {p['gpui_p50_ms']:.3f} | {p['rune_p50_ms']:.3f} | {p['rune_over_gpui']:.3f} |")
        else: report.append(f"| {p['n']} | {p['mode']} | {p['repetition']} | failed | failed pair | — |")
    (OUT/"report.md").write_text("\n".join(report)+"\n",encoding="utf-8")
    write("queue-status.json",{"tasks":[{**t,"run_status":("pass" if not failed else "failed") if t["id"]=="Q03" else ("partial_pass" if not failed else "partial_failed") if t.get("driver")=="headless-grid" else "documented_not_measured" if t.get("driver")=="source-audit" else "not_run"} for t in QUEUE["tasks"]]})
    return int(bool(failed))
if __name__=="__main__":
    sys.exit(main())
