import csv,json,os,pathlib,random,statistics,subprocess
p=pathlib.Path("out").resolve()
def sim(*args,**kw):
    return subprocess.check_output(["xcrun","simctl",*args], text=True, **kw)
device_types=json.loads(sim("list","-j","devices","available"))["devices"]
runtime=sorted((k for k in device_types if ".iOS-" in k),
               key=lambda k:tuple(map(int,k.split(".iOS-",1)[1].split("-"))),reverse=True)
dev=next((d for r in runtime for d in device_types[r] if d["name"].startswith("iPhone")),None)
if not dev: raise RuntimeError("No iPhone simulator is installed")
udid=dev["udid"]
if dev["state"]!="Booted": sim("boot",udid,timeout=90)
sim("bootstatus",udid,"-b",timeout=240)
(p/"device.json").write_text(json.dumps(dev,indent=2))
modes=[("hermes","source","js"),("hermes","bytecode","hbc"),("qjs","source","js"),("qjs","bytecode","qbc")]
rng=random.Random(421)
with (p/"samples.jsonl").open("w") as f:
    for i in range(10):
        rng.shuffle(modes)
        for engine,mode,suffix in modes:
            result=sim("spawn",udid,str(p/f"{engine}-bench"),mode,str(p/f"numeric.{suffix}"),timeout=60)
            record=json.loads(result)
            if record["checksum"]!=63968000 or record["target"]!="ios-simulator":
                raise RuntimeError(f"invalid target or checksum: {record}")
            f.write(json.dumps(dict(record,round=i))+"\n")
            f.flush()
rows=[json.loads(l) for l in (p/"samples.jsonl").read_text().splitlines()]
with (p/"summary.csv").open("w") as f:
    w=csv.writer(f)
    metrics=("file_read_ns","vm_init_ns","eval_ns","rss_empty_vm_bytes","rss_after_eval_bytes","peak_rss_bytes")
    w.writerow(["engine","format","n",*metrics])
    for e in sorted({r["engine"] for r in rows}):
        for m in ["source","bytecode"]:
            matches=[r for r in rows if (r["engine"],r["format"])==(e,m)]
            assert len(matches)==10
            w.writerow([e,m,len(matches),*[statistics.median(r[k] for r in matches) for k in metrics]])
print((p/"summary.csv").read_text())
