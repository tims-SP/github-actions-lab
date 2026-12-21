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
    shutil.copyfile(sources["gpui"]/"crates/gpui/src/text_system/line_layout.rs",OUT/"gpui-pinned-line-layout.rs")
    base.write("environment.json",{"pins":base.PINS,"lab_sha":os.getenv("GITHUB_SHA"),"font_sha256":hashlib.sha256(font.read_bytes()).hexdigest(),"scope":"Linux single-line caret and hit-test API observations. Same Inter bytes; fallback may differ. Rune doc-hidden exports, not a stable production integration contract."})
    bins={};builds={}
    for e in base.ENGINES:
        fx=base.WORK/("text-"+e);(fx/"src").mkdir(parents=True,exist_ok=True)
        dep=('gpui={path="../gpui/crates/gpui",default-features=false}\ngpui_wgpu={path="../gpui/crates/gpui_wgpu"}\n' if e=="gpui" else 'rune={path="../rune/crates/rune",default-features=false,features=["full-runtime","text-full","retained-paint"]}\n')
        (fx/"Cargo.toml").write_text('[package]\nname="text-'+e+'"\nversion="0.1.0"\nedition="2024"\n[dependencies]\n'+dep+base.PROFILE)
        shutil.copyfile(base.HERE/("caret_"+e+".rs"),fx/"src/main.rs");shutil.copyfile(font,fx/"src/font.ttf");shutil.copyfile(sources[e]/"Cargo.lock",fx/"Cargo.lock")
        try:
            base.command(["cargo","+"+base.PINS["rust"],"build","--release","-j","2"],fx,e+"-text-build.log")
            bins[e]=fx/"target/release"/("text-"+e);shutil.copyfile(fx/"Cargo.lock",OUT/(e+"-text-Cargo.lock"));builds[e]={"status":"built"}
        except Exception as exc:builds[e]={"status":"failed","error":repr(exc)}
        base.write("build.json",builds)
    import math
    corpus={"ascii":"ABC xyz 012","rtl":"אבגדה","bidi":"ABC אבג XYZ","rtl_mixed":"אבג ABCD דהו","rtl_arabic":"مرحبا","combining":"e\u0301 X","emoji":"A 👩‍💻 Z","cjk":"中文 日本語 한국어"}
    rows=[]
    for lang,s in corpus.items():
        cp={len(s[:i].encode()) for i in range(len(s)+1)}
        graphemes=cp.copy()
        if lang=="combining":graphemes.discard(1)
        if lang=="emoji":graphemes-={6,9}
        for e in base.ENGINES:
            stem=e+"-"+lang
            row={"engine":e,"case":lang,"status":"error","codepoint_boundaries":sorted(cp),"expected_grapheme_boundaries":sorted(graphemes)}
            try:
                with (OUT/(stem+".jsonl")).open("w") as o,(OUT/(stem+".stderr")).open("w") as err:
                    subprocess.run([str(bins[e]),lang],stdout=o,stderr=err,timeout=120,check=True)
                data=[json.loads(l) for l in (OUT/(stem+".jsonl")).read_text().splitlines() if l.startswith("{")]
                header=[d for d in data if "width" in d]
                assert len(header)==1 and header[0]["len"]==len(s.encode())
                width=header[0]["width"]
                carets=[d for d in data if "byte" in d]
                scans=[d for d in data if "scan_x" in d]
                glyphs=[d for d in data if "glyph" in d]
                assert [d["byte"] for d in carets]==sorted(cp) and len(scans)==math.ceil(width*2)+1
                xs=[d["x"] for d in carets]
                hits=[d["hit"] for d in carets+scans]
                checks={"finite_geometry":math.isfinite(width) and all(math.isfinite(x) for x in xs),"hit_utf8_boundary":all(h in cp for h in hits),"hit_grapheme_boundary":all(h in graphemes for h in hits)}
                scan_hits={d["hit"] for d in scans}
                if lang in ("ascii","rtl"):
                    checks["visual_direction"]=all((b>a if lang=="ascii" else b<a) for a,b in zip(xs,xs[1:]))
                    checks["caret_roundtrip"]=all(d["byte"]==d["hit"] for d in carets)
                    checks["scan_reaches_all_graphemes"]=scan_hits==graphemes
                if lang=="rtl_arabic":
                    # Allow coincident caret positions within a shaped cluster.
                    checks["visual_direction"]=all(b<=a+0.01 for a,b in zip(xs,xs[1:]))
                    checks["distinct_interior_scan_hits"]=len(scan_hits-{0,len(s.encode())})>=1
                if lang in ("bidi","rtl_mixed"):
                    # Interior boundaries of the embedded directional run only;
                    # exclude run edges where caret affinity can be ambiguous.
                    indices=(6,8) if lang=="bidi" else (8,9,10)
                    internal=[d for d in carets if d["byte"] in indices]
                    assert len(internal)==len(indices)
                    ix=[d["x"] for d in internal]
                    checks["embedded_run_direction"]=all((b<a if lang=="bidi" else b>a) for a,b in zip(ix,ix[1:]))
                    checks["embedded_run_roundtrip"]=all(d["byte"]==d["hit"] for d in internal)
                    checks["embedded_run_scan_coverage"]=set(indices)<=scan_hits
                row.update(status="pass" if all(checks.values()) else "fail",checks=checks,width=width,carets=carets,scan_count=len(scans),distinct_scan_hits=sorted(scan_hits),invalid_grapheme_hits=sorted(set(hits)-graphemes),glyph_count=len(glyphs) if e=="gpui" else None,zero_glyph_count=sum(d["glyph"]==0 for d in glyphs) if e=="gpui" else None)
            except Exception as exc:
                row["error"]=repr(exc)
            rows.append(row)
            base.write("caret-results.json",rows)
    return int(any(r["status"]!="pass" for r in rows))
if __name__=="__main__":sys.exit(main())
