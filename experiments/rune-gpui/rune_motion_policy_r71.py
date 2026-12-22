from pathlib import Path
import json, shutil, subprocess, os
import run as base

def main():
    base.OUT.mkdir(parents=True,exist_ok=True)
    p=base.PINS["rune"]
    src=base.WORK/"rune"
    src.mkdir(parents=True,exist_ok=True)
    for cmd in (["git","init"],["git","fetch","--depth=1",p["repo"],p["sha"]],["git","checkout","--detach","FETCH_HEAD"]):
        base.command(cmd,src,"motion-policy-checkout.log")
    assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=src,text=True).strip()==p["sha"]
    fx=base.WORK/"rune-fixture"
    (fx/"src").mkdir(parents=True,exist_ok=True)
    (fx/"Cargo.toml").write_text('[package]\nname="rune-motion-policy"\nversion="0.1.0"\nedition="2024"\n[dependencies]\nrune={path="../rune/crates/rune",default-features=false,features=["full-runtime","text-full","retained-paint","headless"]}\nrune-embed={path="../rune/crates/rune-embed"}\nserde_json="1"\n'+base.PROFILE)
    shutil.copyfile(base.HERE/"rune_motion_policy_r71.rs",fx/"src/main.rs")
    shutil.copyfile(src/"Cargo.lock",fx/"Cargo.lock")
    base.write("scope.json",{"pins":base.PINS,"lab_sha":os.getenv("GITHUB_SHA"),"reference_runs":[50523005693,50575438055],"scope":"isolated Rune public convenience vs explicit instant, reduced-motion true/false, color-only vs geometry+color, 60/120 Hz simulated dt, two fresh hosts per case; no paired benchmark"})
    base.command(["cargo","+"+base.PINS["rust"],"build","--release","-j","2"],fx,"motion-policy-build.log")
    shutil.copyfile(fx/"Cargo.lock",base.OUT/"Cargo.lock")
    exe=fx/"target/release/rune-motion-policy"
    with (base.OUT/"stdout.json").open("w") as out,(base.OUT/"stderr.log").open("w") as err:
        result=subprocess.run([str(exe.resolve())],cwd=fx,stdout=out,stderr=err,timeout=120)
    assert result.returncode==0
    data=json.loads((base.OUT/"stdout.json").read_text().strip().splitlines()[-1])
    assert len(data["rows"])==32
    assert all(len(r["samples"])==r["hz"]*2 for r in data["rows"])
    summary={k:v for k,v in data.items() if k!="rows"}
    summary["rows"]=[{k:v for k,v in r.items() if k!="samples"} for r in data["rows"]]
    base.write("summary.json",summary)
    print(json.dumps(summary,indent=2),flush=True)
    # Default convenience is observational, not an immediate-update pass gate.
    assert data["explicit_instant_all_first_frame"] and data["all_settled"], "semantic gate failed; preserved raw samples"

if __name__=="__main__":main()
