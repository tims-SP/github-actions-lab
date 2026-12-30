from pathlib import Path
import json,struct,gzip,base64,hashlib
d=Path(__file__).resolve().parent.parent
w=gzip.decompress(base64.b64decode(''.join(p.read_text(encoding="utf-8").strip() for p in sorted((d/'fixtures').glob('guest-*.b64')))))
assert hashlib.sha256(w).hexdigest()=='ef95f25cde20a9f7b46bd85ad5526e4edeb4785d2c45e24dd2591cc9cd7f9a3a'
(d/'guest.wasm').write_bytes(w)
rows=json.loads((d/'fixtures/trace.json').read_text(encoding="utf-8"))
with (d/'trace.bin').open('wb') as f:
 f.write(struct.pack('<I',len(rows)))
 for a,v in rows:
  b=json.dumps(v,ensure_ascii=False,separators=(',',':')).encode()
  f.write(struct.pack('<II',a,len(b)));f.write(b)
print('PASS_FIXED_GUEST',len(w),len(rows))
