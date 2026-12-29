from pathlib import Path
import subprocess, json
base=Path('websys/crates/web-sys/webidls/enabled')
converter='upstream/target/release/webidl2wit'
parser='wasm-tools-1.264.0-x86_64-linux/wasm-tools'
names=['Blob','AbortController','AbortSignal','EventTarget','FileReader','Performance','Storage','Node','URL','DOMPoint','TextEncoder','TextDecoder']
results=[]
for name in names:
    file=base/(name+'.webidl')
    dest=Path('results')/(name+'.wit')
    if not file.exists():
        results.append({'name':name, 'status':'missing'}); continue
    p=subprocess.run([converter,'-i',str(file),'-o',str(dest)],capture_output=True,text=True)
    log=p.stdout+p.stderr
    row={'name':name,'converter_exit':p.returncode}
    if p.returncode==0 and dest.exists():
        q=subprocess.run([parser,'component','wit',str(dest)],capture_output=True,text=True)
        row['parser_exit']=q.returncode; log+='\n'+q.stdout+q.stderr
    (Path('results')/(name+'.log')).write_text(log)
    results.append(row)
    print(row,log[:600])
Path('results/coverage.json').write_text(json.dumps(results,indent=2))
