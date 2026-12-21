import collections, hashlib, json, os, pathlib, shutil, subprocess, sys
out=pathlib.Path("evidence").resolve()
pins=json.loads(pathlib.Path("experiments/rune-gpui/pins.json").read_text())
work=pathlib.Path("engine-work").resolve()
work.mkdir(exist_ok=True)
profile="""[profile.release]
opt-level=3
lto=false
codegen-units=16
debug=false
incremental=false
"""
archive="501696e657ca6de364c93bb0e4ec77be08fd1a78"
subprocess.run(["git","fetch","--depth=1","origin",archive],check=True)
def save(path,obj):
    path.write_text(json.dumps(obj,indent=2)+"\n")
summary=[]
save(out/"scope.json",{"lab_sha":os.environ.get("GITHUB_SHA"),"pins":pins,"archive":archive,"target":"x86_64-unknown-linux-gnu","scope":"Cargo metadata --locked --filter-platform for the exact archived lockfiles and dependency manifests of R15 GPU target and R56 text fixtures. Root reachable non-dev resolution, not a compiler-unit graph, binary contents, performance or quality score."})
for e in ("gpui","rune"):
    src=work/e
    src.mkdir(exist_ok=True)
    subprocess.run(["git","init",str(src)],check=True)
    subprocess.run(["git","-C",str(src),"fetch","--depth=1",pins[e]["repo"],pins[e]["sha"]],check=True)
    subprocess.run(["git","-C",str(src),"checkout","--detach","FETCH_HEAD"],check=True)
    assert subprocess.check_output(["git","-C",str(src),"rev-parse","HEAD"],text=True).strip()==pins[e]["sha"]
for workload in ("gpu","text"):
    for e in ("gpui","rune"):
        label=workload+"-"+e
        row={"fixture":label,"status":"error"}
        dest=out/label
        dest.mkdir()
        try:
            fx=work/label
            (fx/"src").mkdir(parents=True,exist_ok=True)
            if workload=="gpu":
                dep=('gpui={path="../gpui/crates/gpui",default-features=false,features=["bench-support"]}\ngpui_wgpu={path="../gpui/crates/gpui_wgpu",features=["bench-support"]}\nenv_logger="0.11"\n' if e=="gpui" else 'rune={path="../rune/crates/rune",default-features=false,features=["headless","text-full","wgsl-compiler","retained-paint"]}\nbytemuck="1"\n')
                root="runs/50564824960-1/targets-pair-linux/"
                source=pathlib.Path("experiments/rune-gpui")/("targets_"+e+".rs")
                shutil.copyfile(source,fx/"src/main.rs")
            else:
                dep=('gpui={path="../gpui/crates/gpui",default-features=false}\ngpui_wgpu={path="../gpui/crates/gpui_wgpu"}\n' if e=="gpui" else 'rune={path="../rune/crates/rune",default-features=false,features=["full-runtime","text-full","retained-paint"]}\n')
                root="runs/50891349746-1/caret-pair-linux/"
                (fx/"src/main.rs").write_bytes(subprocess.check_output(["git","show",archive+":"+root+"caret_"+e+".rs"]))
            manifest='[package]\nname="'+label+'"\nversion="0.1.0"\nedition="2024"\n[dependencies]\n'+dep+profile
            (fx/"Cargo.toml").write_text(manifest)
            lock=subprocess.check_output(["git","show",archive+":"+root+e+"-"+workload+"-Cargo.lock"])
            (fx/"Cargo.lock").write_bytes(lock)
            shutil.copyfile(fx/"Cargo.toml",dest/"Cargo.toml")
            shutil.copyfile(fx/"Cargo.lock",dest/"Cargo.lock")
            shutil.copyfile(fx/"src/main.rs",dest/"main.rs")
            with (dest/"cargo.log").open("w") as log:
                data=subprocess.check_output(["cargo","+"+pins["rust"],"metadata","--locked","--format-version","1","--filter-platform","x86_64-unknown-linux-gnu"],cwd=fx,stderr=log)
            assert (fx/"Cargo.lock").read_bytes()==lock
            (dest/"metadata.json").write_bytes(data)
            meta=json.loads(data)
            nodes={n["id"]:n for n in meta["resolve"]["nodes"]}
            packages={p["id"]:p for p in meta["packages"]}
            root_id=meta["resolve"]["root"]
            assert root_id and packages[root_id]["name"]==label
            seen=set()
            edges=set()
            stack=[root_id]
            while stack:
                cur=stack.pop()
                if cur in seen: continue
                seen.add(cur)
                for d in nodes[cur]["deps"]:
                    kinds={k["kind"] or "normal" for k in d["dep_kinds"] if k["kind"]!="dev"}
                    if not kinds: continue
                    stack.append(d["pkg"])
                    edges.update((cur,d["pkg"],kind) for kind in kinds)
            assert len(seen)>1 and edges
            versions=collections.defaultdict(set)
            sources=collections.Counter()
            graph=[]
            for pid in sorted(seen-{root_id}):
                p=packages[pid]
                versions[p["name"]].add(p["version"])
                source=(p["source"] or "path").split("+",1)[0]
                sources[source]+=1
                graph.append({"id":pid,"name":p["name"],"version":p["version"],"source":p["source"],"features":nodes[pid]["features"]})
            save(dest/"reachable.json",{"root":root_id,"packages":graph,"edges":sorted(edges)})
            row.update(status="pass",lock_sha256=hashlib.sha256(lock).hexdigest(),packages_excluding_fixture=len(graph),sources=dict(sources),unique_dependency_edges=len({(a,b) for a,b,k in edges}),typed_edges=len(edges),multi_version_names={n:sorted(v) for n,v in sorted(versions.items()) if len(v)>1})
        except Exception as exc:
            row["error"]=repr(exc)
        summary.append(row)
        save(out/"summary.json",summary)
print(json.dumps(summary,indent=2))
sys.exit(int(any(x["status"]!="pass" for x in summary)))
