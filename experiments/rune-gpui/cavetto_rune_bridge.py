"""R21: isolate the public Rune headless feature for named-node inspection; compare to R20 lean build."""
import json
import shutil
import subprocess
import os
import run as base

CAVETTO_SHA = "d3570cc095b9d5b8c6c1c8ae689e320605c059a9"

def checkout(repo, sha, target):
    target.mkdir(parents=True, exist_ok=True)
    for cmd in (["git", "init"], ["git", "fetch", "--depth=1", repo, sha],
                ["git", "checkout", "--detach", "FETCH_HEAD"]):
        base.command(cmd, target, "bridge-checkout.log")
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=target, text=True).strip() == sha

def main():
    base.OUT.mkdir(parents=True, exist_ok=True)
    base.write("bridge-scope.json", {
        "lab_sha": os.getenv("GITHUB_SHA"), "cavetto_sha": CAVETTO_SHA,
        "pins": base.PINS, "rune_features": ["full-runtime", "text-full", "retained-paint", "headless"], "default_features": False, "reference_run": 50601710084, "scope": "actual Scene/HostEvent, headless Rune, narrow fixture subset; not production backend or paired benchmark"
    })
    checkout(base.PINS["rune"]["repo"], base.PINS["rune"]["sha"], base.WORK/"rune")
    checkout("https://github.com/tims-SP/Cavetto.git", CAVETTO_SHA, base.WORK/"cavetto")
    fixture=base.WORK/"rune-fixture"
    (fixture/"src").mkdir(parents=True,exist_ok=True)
    (fixture/"Cargo.toml").write_text(
        '[package]\nname="cavetto-rune-bridge"\nversion="0.1.0"\nedition="2024"\n[dependencies]\n'
        'rune={path="../rune/crates/rune",default-features=false,features=["full-runtime","text-full","retained-paint","headless"]}\n'
        'rune-embed={path="../rune/crates/rune-embed"}\n'
        'cavetto-scene-mutation={path="../cavetto/crates/cavetto-scene-mutation"}\n'
        'serde_json="1"\n'+base.PROFILE, encoding="utf-8")
    shutil.copyfile(base.HERE/"cavetto_rune_bridge.rs",fixture/"src/main.rs")
    shutil.copyfile(base.WORK/"rune"/"Cargo.lock",fixture/"Cargo.lock")
    base.command(["cargo","+"+base.PINS["rust"],"build","--release","-j","2"],fixture,"bridge-build.log")
    shutil.copyfile(fixture/"Cargo.lock",base.OUT/"bridge-Cargo.lock")
    exe=fixture/"target/release/cavetto-rune-bridge"
    with (base.OUT/"bridge-run.log").open("w", encoding="utf-8") as f:
        p=subprocess.run([str(exe.resolve())],cwd=fixture,stdout=f,stderr=subprocess.STDOUT,timeout=120)
    output=(base.OUT/"bridge-run.log").read_text()
    print(output,flush=True)
    assert p.returncode==0
    result=json.loads(output.strip().splitlines()[-1])
    assert result["status"]=="pass" and result["assertion_groups"]==4
    result["rune_feature_variant"] = "lean-plus-headless"
    result["reference_run"] = 50601710084
    result["named_helpers_pass"] = all(result[k] for k in ("named_click_b_pass", "node_rect_a_available", "node_rect_b_available"))
    base.write("bridge-result.json",result)
    print("R21 named helpers pass:", result["named_helpers_pass"], flush=True)

if __name__=="__main__":
    main()
