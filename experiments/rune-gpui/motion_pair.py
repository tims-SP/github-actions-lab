"""Same physical spring parameters, native UI APIs, deterministic CPU geometry.
Actual time-to-present and native compositor not measured. Forced GPUI draw vs Rune frame.
"""
import json,os,shutil,statistics,subprocess,sys,time,math
import run as base
OUT=base.OUT
def build(e):
    src=base.WORK/e;fx=base.WORK/("motion-"+e)
    src.mkdir(exist_ok=True);(fx/"src").mkdir(parents=True,exist_ok=True)
    p=base.PINS[e];log=e+"-motion-build.log"
    for cmd in (["git","init"],["git","fetch","--depth=1",p["repo"],p["sha"]],["git","checkout","--detach","FETCH_HEAD"]):base.command(cmd,src,log)
    assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=src,text=True).strip()==p["sha"]
    dep=('gpui={path="../gpui/crates/gpui",default-features=false,features=["test-support"]}\n' if e=="gpui" else 'rune={path="../rune/crates/rune",default-features=false,features=["full-runtime","text-full","retained-paint"]}\n')
    (fx/"Cargo.toml").write_text('[package]\nname="motion-'+e+'"\nversion="0.1.0"\nedition="2024"\n[dependencies]\n'+dep+base.PROFILE)
    shutil.copyfile(base.HERE/("motion_"+e+".rs"),fx/"src/main.rs")
    shutil.copyfile(src/"Cargo.lock",fx/"Cargo.lock")
    t=time.monotonic()
    base.command(["cargo","+"+base.PINS["rust"],"build","--release","-j","2"],fx,log)
    shutil.copyfile(fx/"Cargo.lock",OUT/(e+"-motion-Cargo.lock"))
    return fx/"target/release"/("motion-"+e),time.monotonic()-t


def analytic_width(f,hz,mode):
    # Critically damped exact solution, with continuous x and v at the input timestamp.
    w=2*math.pi/0.5
    t=f/hz
    def segment(t,x0,v0,goal):
        d=x0-goal
        return goal+(d+(v0+w*d)*t)*math.exp(-w*t)
    event=(hz//4)/hz
    if mode=="retarget" and t>=event:
        x0=segment(event,20.,0.,100.)
        v0=80*w*w*event*math.exp(-w*event)
        return segment(t-event,x0,v0,40.)
    return segment(t,20.,0.,100.)

def sample(exe,e,n,hz,mode,rep):
    stem=f"{e}-{n}-{hz}-{mode}-{rep}"
    with (OUT/(stem+".jsonl")).open("w") as out,(OUT/(stem+".stderr")).open("w") as err:
        subprocess.run([str(exe),str(n),str(hz),mode],stdout=out,stderr=err,timeout=180,check=True)
    frames=[json.loads(l) for l in (OUT/(stem+".jsonl")).read_text().splitlines() if l.startswith("{")]
    assert [f["frame"] for f in frames]==list(range(hz*2+1))
    widths=[f["width"] for f in frames]
    assert all(math.isfinite(w) and 0<w<160 for w in widths)
    assert abs(widths[0]-20)<2, f"initial spring jumped {widths[0]}"
    assert max(widths)>60 and any(25<w<60 for w in widths), "intermediate motion missing"
    final=40 if mode=="retarget" else 100
    assert abs(widths[-1]-final)<0.5, f"settling failed {widths[-1]}"
    oracle_max=max(abs(w-analytic_width(f,hz,mode)) for f,w in enumerate(widths))
    assert oracle_max<=2.0, f"analytic trajectory deviation {oracle_max}"
    # Compare active samples only, before retarget; its two-pass cost is reported separately.
    active=[f["frame_ms"] for f in frames[1:hz//4] if math.isfinite(f["frame_ms"])]
    assert len(active)==hz//4-1
    return dict(status="pass",engine=e,n=n,hz=hz,mode=mode,rep=rep,frames=frames,active_p50_ms=statistics.median(active),final_width=widths[-1],oracle_max_delta_px=oracle_max,retarget_event_ms=frames[hz//4]["frame_ms"] if mode=="retarget" else None)
def main():
    base.write("environment.json",{"pins":base.PINS,"lab_sha":os.getenv("GITHUB_SHA"),"scope":"CPU native spring UI draw-list; same physical parameters k=(2*pi/0.5)^2,c=2*(2*pi/0.5),m=1; virtual clock, width changes, real geometry and colors. GPUI forced draw; Rune frame steps. Retarget timestamp aligned using two documented frame calls on Rune event frame only; active CPU medians exclude event frame. Independent analytic oracle <=2px in addition to original paired <=2px; event-frame timing recorded separately, not a one-pass comparison. No actual display, GPU, compositor or frame scheduling performance claim."})
    bins={};builds={}
    for e in base.ENGINES:
        try:bins[e],t=build(e);builds[e]={"status":"built","seconds":t}
        except Exception as exc:builds[e]={"status":"failed","error":repr(exc)}
        base.write("build.json",builds)
    rows=[];pairs=[]
    for n in (32,128,256):
        for hz in (60,120):
            for mode in ("step","retarget"):
                for rep in range(3):
                    by={}
                    for e in (base.ENGINES if rep%2==0 else base.ENGINES[::-1]):
                        try:r=sample(bins[e],e,n,hz,mode,rep)
                        except Exception as exc:r=dict(status="failed",engine=e,n=n,hz=hz,mode=mode,rep=rep,error=repr(exc))
                        rows.append(r);by[e]=r;base.write("samples.json",rows)
                    a,b=(by[e] for e in base.ENGINES)
                    p=dict(n=n,hz=hz,mode=mode,rep=rep,gpui=a["status"],rune=b["status"],status="failed")
                    if a["status"]==b["status"]=="pass":
                        x=[f["width"] for f in a["frames"]];y=[f["width"] for f in b["frames"]]
                        delta=max(abs(u-v) for u,v in zip(x,y))
                        p.update(status="pass" if delta<=2.0 else "trajectory_mismatch",max_width_delta_px=delta,gpui_ms=a["active_p50_ms"],rune_ms=b["active_p50_ms"],gpui_oracle_delta_px=a["oracle_max_delta_px"],rune_oracle_delta_px=b["oracle_max_delta_px"],gpui_retarget_event_ms=a["retarget_event_ms"],rune_retarget_event_ms=b["retarget_event_ms"])
                    pairs.append(p);base.write("pairs.json",pairs)
    return int(any(p["status"]!="pass" for p in pairs))
if __name__=="__main__":sys.exit(main())
