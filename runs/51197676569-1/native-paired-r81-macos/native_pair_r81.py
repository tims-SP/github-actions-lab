import json, pathlib, subprocess, sys, hashlib
out=pathlib.Path(sys.argv[1]); w,h=64,32; groups=[]; outputs={}; failed=False
def expected(phase):
    u=32+(phase*29)%192-128
    v=32+(phase*71+53)%192-128
    def q(x): return max(0,min(255,round(x)))
    raw=bytearray()
    for y in range(h):
        for x in range(w):
            l=(x*13+y*61+phase*37)%256
            raw.extend((q(l+1.402*v),q(l-0.344136*u-0.714136*v),q(l+1.772*u),255))
    return raw
for phase in range(15):
    (out/f'expected-{phase}.rgba').write_bytes(expected(phase))
for engine,exe in zip(('rune','gpui'),sys.argv[2:]):
    p=out/engine; p.mkdir()
    with (p/'stdout.jsonl').open('w') as stdout,(p/'stderr.log').open('w') as stderr:
        proc=subprocess.run([exe,str(p),str(w),str(h)],stdout=stdout,stderr=stderr,timeout=180)
    (p/'exit.txt').write_text(str(proc.returncode)); failed|=proc.returncode!=0
    for phase in range(15):
        path=p/f'phase-{phase}.rgba'
        if not path.exists():
            groups.append(dict(engine=engine,phase=phase,status='missing')); failed=True; continue
        raw=path.read_bytes(); exp=expected(phase)
        if len(raw)!=len(exp):
            groups.append(dict(engine=engine,phase=phase,status='wrong_size')); failed=True; continue
        delta=[abs(a-b) for a,b in zip(raw,exp)]
        errors=sum(d>(0 if i%4==3 else 2) for i,d in enumerate(delta))
        failed|=errors!=0
        groups.append(dict(engine=engine,phase=phase,status='pass' if not errors else 'fail',pixels=w*h,errors=errors,max_error=max(delta),sha256=hashlib.sha256(raw).hexdigest()))
        outputs[engine,phase]=raw
pairs=[]
for phase in range(15):
    if ('rune',phase) not in outputs or ('gpui',phase) not in outputs: continue
    a,b=outputs['rune',phase],outputs['gpui',phase]
    pairs.append(dict(phase=phase,max_error=max(abs(x-y) for x,y in zip(a,b))))
summary=dict(status='fail' if failed else 'pass',groups=groups,pairs=pairs,scope='BT.601 full-range constant chroma per phase, spatially varying luma, SDR RGBA, same hosted Intel macOS virtual Metal adapter; no performance, chroma interpolation, HDR or physical GPU claim')
(out/'summary.json').write_text(json.dumps(summary,indent=2)); print(json.dumps(summary),flush=True)
sys.exit(int(failed))
