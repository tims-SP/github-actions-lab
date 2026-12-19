"""Real line-layout API comparison, common font, same corpus; not a rasterization or text quality claim."""
import hashlib,json,os,shutil,statistics,subprocess,sys,time
import run as base
OUT=base.OUT

def main():
    sources={}
    for e,p in base.PINS.items():
        if e not in base.ENGINES:continue
        s=base.WORK/e;s.mkdir(exist_ok=True)
        for cmd in (["git","init"],["git","fetch","--depth=1",p["repo"],p["sha"]],["git","checkout","--detach","FETCH_HEAD"]):base.command(cmd,s,e+"-text-build.log")
        assert subprocess.check_output(["git","rev-parse","HEAD"],cwd=s,text=True).strip()==p["sha"]
        sources[e]=s
    font=sources["rune"]/"crates/rune/assets/Inter-Regular.ttf"
    base.write("environment.json",{"pins":base.PINS,"lab_sha":os.getenv("GITHUB_SHA"),"font_sha256":hashlib.sha256(font.read_bytes()).hexdigest(),"scope":"Linux line-layout/cached lookup. Shared Inter bytes; fallback selection may differ. Multilingual widths are smoke evidence only; no glyph/pixel parity or native Windows/macOS backend claim."})
    bins={};builds={}
    for e in base.ENGINES:
        fx=base.WORK/("text-"+e);(fx/"src").mkdir(parents=True,exist_ok=True)
        dep=('gpui={path="../gpui/crates/gpui",default-features=false}\ngpui_wgpu={path="../gpui/crates/gpui_wgpu"}\n' if e=="gpui" else 'rune={path="../rune/crates/rune",default-features=false,features=["full-runtime","text-full","retained-paint"]}\n')
        (fx/"Cargo.toml").write_text('[package]\nname="text-'+e+'"\nversion="0.1.0"\nedition="2024"\n[dependencies]\n'+dep+base.PROFILE)
        shutil.copyfile(base.HERE/("text_"+e+".rs"),fx/"src/main.rs");shutil.copyfile(font,fx/"src/font.ttf");shutil.copyfile(sources[e]/"Cargo.lock",fx/"Cargo.lock")
        try:
            base.command(["cargo","+"+base.PINS["rust"],"build","--release","-j","2"],fx,e+"-text-build.log")
            bins[e]=fx/"target/release"/("text-"+e);shutil.copyfile(fx/"Cargo.lock",OUT/(e+"-text-Cargo.lock"));builds[e]={"status":"built"}
        except Exception as exc:builds[e]={"status":"failed","error":repr(exc)}
        base.write("build.json",builds)
    rows=[];pairs=[]
    for lang in ("latin","cjk","emoji","bidi","combining"):
        for mode in ("cold","warm"):
            for rep in range(3):
                by={}
                for e in (base.ENGINES if rep%2==0 else base.ENGINES[::-1]):
                    stem=f"{e}-{lang}-{mode}-{rep}"
                    row={"engine":e,"lang":lang,"mode":mode,"rep":rep,"status":"failed"}
                    try:
                        with (OUT/(stem+".jsonl")).open("w") as o,(OUT/(stem+".stderr")).open("w") as err:
                            subprocess.run([str(bins[e]),lang,mode,"21"],stdout=o,stderr=err,timeout=180,check=True)
                        data=[json.loads(l) for l in (OUT/(stem+".jsonl")).read_text().splitlines() if l.startswith("{")]
                        vals=[d["us_per_line"] for d in data if "us_per_line" in d]
                        summary=[d for d in data if "width" in d]
                        assert len(vals)==21 and len(summary)==1 and summary[0]["cache_reused"]
                        row.update(status="pass",samples_us=vals,p50_us=statistics.median(vals),summary=summary[0])
                    except Exception as exc:row["error"]=repr(exc)
                    rows.append(row);by[e]=row;base.write("samples.json",rows)
                a,b=(by[e] for e in base.ENGINES)
                p=dict(lang=lang,mode=mode,rep=rep,gpui=a["status"],rune=b["status"],status="failed")
                if a["status"]==b["status"]=="pass":
                    p.update(status="pass",gpui_p50_us=a["p50_us"],rune_p50_us=b["p50_us"],gpui_width=a["summary"]["width"],rune_width=b["summary"]["width"])
                    # Only Latin shares primary face and can support a strict width equivalence check.
                    if lang=="latin" and abs(p["gpui_width"]-p["rune_width"])>max(1.,p["gpui_width"]*.02):p["status"]="width_mismatch"
                pairs.append(p);base.write("pairs.json",pairs)
    return int(any(p["status"]!="pass" for p in pairs))
if __name__=="__main__":sys.exit(main())
