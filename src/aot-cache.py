# Small lab-only compiler cache for trusted fixtures; atomically publish outputs.
import hashlib, json, pathlib, subprocess, sys, time, platform, os
compiler, source, output, *flags = sys.argv[1:]
source=pathlib.Path(source);output=pathlib.Path(output);cache=pathlib.Path("aot-cache");cache.mkdir(exist_ok=True)
identity={"wasm":hashlib.sha256(source.read_bytes()).hexdigest(),"compiler":hashlib.sha256(pathlib.Path(compiler).read_bytes()).hexdigest(),"target":platform.machine(),"flags":flags}
key=hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()
p=cache/(key+".aot")
t=time.perf_counter_ns()
if p.is_file():
 mode="HIT"
else:
 mode="MISS"
 tmp=p.with_suffix(".tmp")
 subprocess.run([compiler,*flags,"-o",str(tmp),str(source)],check=True)
 os.replace(tmp,p)
output.write_bytes(p.read_bytes())
print(f"PASS_AOT_CACHE {mode} ms={(time.perf_counter_ns()-t)/1e6:.3f} bytes={output.stat().st_size} key={key}",flush=True)
