from pathlib import Path
import json,subprocess
base=Path('websys/crates/web-sys/webidls/enabled')
out=Path('results');out.mkdir(exist_ok=True)
groups={'simple':['Storage','TextEncoder','TextDecoder'],'events':['AbortController','AbortSignal','EventTarget','Event','FileReader','Blob'],'geometry':['DOMPoint','DOMMatrix','DOMRect'],'all':sorted(p.stem for p in base.glob('*.webidl'))}
rows=[]
for name,files in groups.items():
  src=out/(name+'.webidl');dest=out/(name+'.wit')
  selected=[base/(x+'.webidl') for x in files if (base/(x+'.webidl')).exists()]
  src.write_text('\n'.join(p.read_text() for p in selected))
  p=subprocess.run(['upstream/target/release/webidl2wit','-i',str(src),'-o',str(dest)],capture_output=True,text=True,timeout=180)
  row={'name':name,'files':len(selected),'converter_exit':p.returncode}
  log=p.stdout+p.stderr
  if p.returncode==0 and dest.exists():
    q=subprocess.run(['wasm-tools-1.264.0-x86_64-linux/wasm-tools','component','wit',str(dest)],capture_output=True,text=True)
    row['parser_exit']=q.returncode;log+='\n'+q.stdout+q.stderr
  (out/(name+'.log')).write_text(log)
  print(row,log[:1200]);rows.append(row)
(out/'groups.json').write_text(json.dumps(rows,indent=2))
