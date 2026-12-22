import json, pathlib, subprocess, statistics, sys, hashlib
out=pathlib.Path(sys.argv[1])
binaries={'rune':sys.argv[2],'gpui':sys.argv[3]}
groups=[]
for w,h in [(64,32),(1920,1080)]:
    for round_, order in enumerate([['rune','gpui'],['gpui','rune']]):
        for engine in order:
            p=out/f'{w}x{h}-{round_}-{engine}'
            p.mkdir()
            with (p/'stdout.jsonl').open('w') as stdout,(p/'stderr.log').open('w') as stderr:
                proc=subprocess.run([binaries[engine],str(p),str(w),str(h)],stdout=stdout,stderr=stderr,timeout=180)
            (p/'exit.txt').write_text(str(proc.returncode))
            assert proc.returncode==0, str(p)
            rows=[json.loads(l) for l in (p/'stdout.jsonl').read_text().splitlines() if l.startswith('{')]
            assert [r['phase'] for r in rows]==list(range(15))
            assert all(r['pixels']==w*h and r['channel_errors']==0 and r['max_channel_error']<=2 and r['elapsed_ns']>0 for r in rows)
            raw=(p/'last.rgba').read_bytes()
            assert len(raw)==w*h*4
            # Independently verify each final pixel, exact alpha.
            assert all(abs(raw[i]-((i//4%w*13+i//4//w*61+14*37)%256))<=2 if i%4!=3 else raw[i]==255 for i in range(len(raw)))
            groups.append(dict(width=w,height=h,round=round_,engine=engine,samples=12,p50_ms=statistics.median(r['elapsed_ns'] for r in rows[3:])/1e6,sha256=hashlib.sha256(raw).hexdigest()))
            # Keep small raw frames; full-resolution sample is validated and hashed before compression.
            if w>64:
                import gzip
                with gzip.open(p/'last.rgba.gz','wb') as gz: gz.write(raw)
                (p/'last.rgba').unlink()
            print(groups[-1],flush=True)
assert len(groups)==8
(out/'summary.json').write_text(json.dumps(dict(status='pass',groups=groups,scope='Same hosted Intel macOS runner, NV12 native input already constructed, API-level import + offscreen allocation + render + completed CPU RGBA readback. 3 warmups + 12 measured frames per process, AB/BA order. Not GPU-only, display, physical hardware, zero-copy or decode throughput.'),indent=2))
