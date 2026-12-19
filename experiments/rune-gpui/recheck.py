"""R3 diagnosis: configuration-corrected upstream tests and iOS package retry.
Do not change upstream source or erase R3 failures."""
import os, sys, subprocess
import verify as v

def main():
    v.source.mkdir(exist_ok=True)
    for name, cmd in [
        ("git-init", ["git","init"]),
        ("git-fetch", ["git","fetch","--depth=1",v.pin["repo"],v.pin["sha"]]),
        ("git-checkout", ["git","checkout","--detach","FETCH_HEAD"])]:
        if not v.run(name,cmd,level="environment"):return
    assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=v.source,text=True).strip()==v.pin["sha"]
    if v.suite=="ios-retry":
        # Upstream Zed pins Rust 1.98.1; target was installed on 1.99.1 in R3
        # but its shell script ran bare cargo. Use one explicit toolchain for both.
        os.environ["RUSTUP_TOOLCHAIN"]=v.PINS["rust"]
        v.ios()
    elif v.suite=="core-retry":
        # procwatch intentionally disables gauges in release unless opted in.
        v.cargo("text-release-gauges",["test","--locked","--release","-j","2","-p","rune-text","--features","procwatch/release-gauges","--lib","--no-fail-fast"],timeout=2400)
        # The P3 test expects ICC/gamut conversion, disabled in the minimal image feature set.
        v.cargo("media-icc",["test","--locked","--release","-j","2","-p","rune-media-av","--features","rune-image/icc","--lib","--no-fail-fast"],timeout=2400)
        # Use the upstream test profile rather than the production size-optimized profile.
        v.cargo("embed-test-profile",["test","--locked","-j","2","-p","rune-embed","--lib","--no-fail-fast","--","--test-threads=1"],timeout=2400)
        v.cargo("shader-budget-reproduce",["test","--locked","--release","-j","2","-p","rune-gpu","--lib","flat_uber_and_effects_archives_are_word_aligned_sorted_and_valid_spirv"],timeout=1200)
    elif v.suite=="render-retry":
        # Upstream CI uses the test profile with opt-level=s and 32 CGUs for heavy crates.
        packages=["rune","rune-runtime","rune-runtime-a11y","rune-runtime-paint","rune-host","rune-shell","rune-devtools"]
        configs=[arg for p in packages for arg in ("--config",f'profile.test.package.{p}.opt-level="s"',"--config",f"profile.test.package.{p}.codegen-units=32")]
        flags=["test","--locked","-j","1",*configs,"-p","rune","--features","speech,keys-overlay,test-gpu-counters,rune-gpu/test-gpu-counters","--no-fail-fast"]
        v.cargo("integration-test-profile",[*flags,"--test","integration"],timeout=4200)
        v.cargo("public-api-test-profile",[*flags,"--test","public_api"],timeout=1800)
    else:raise ValueError(v.suite)
    v.save()

if __name__=="__main__":
    try:main()
    except Exception as e:
        v.rows.append(dict(name="driver",status="failed",error=repr(e)));v.save()
    sys.exit(int(any(x["status"]=="failed" for x in v.rows) or not v.rows))
