"""Independent readback invariants; no exact Gaussian-kernel equivalence claim."""
import json,pathlib,sys
import numpy as np
p=pathlib.Path(sys.argv[1])
Y,X=np.indices((768,1024))
base=np.zeros((768,1024,4),dtype=np.uint8)
base[:,:,0]=255*(X<512);base[:,:,2]=255*(X>=512);base[:,:,3]=255
uniform=base.copy();uniform[:,:,0]=255;uniform[:,:,2]=0
results=[]
for name,y,expected in [('baseline',None,base),('blur',600,base),('moved',300,base),('wide',300,base),('uniform',None,uniform)]:
    path=p/(name+'.rgba')
    raw=np.frombuffer(path.read_bytes(),dtype=np.uint8).reshape(768,1024,4)
    outside=np.ones((768,1024),dtype=bool) if y is None else ~((X>=478)&(X<546)&(Y>=y-2)&(Y<y+34))
    diff=np.abs(raw.astype(np.int16)-expected.astype(np.int16))
    bad=int(np.any(diff[outside]>1,axis=-1).sum())
    alpha_bad=int((raw[:,:,3]!=255).sum())
    seam=raw[y+16,512].tolist() if y is not None else None
    ok=bad==0 and alpha_bad==0 and (seam is None or (seam[0]>20 and seam[2]>20 and seam[1]<=1))
    results.append(dict(case=name,pass_=bool(ok),outside_checked=int(outside.sum()),outside_bad=bad,alpha_bad=alpha_bad,seam=seam))
(p/'summary.json').write_text(json.dumps(dict(status='pass' if all(r['pass_'] for r in results) else 'failed',scope='Rune-only offscreen Vulkan backdrop blur invariants; not exact Gaussian oracle, not physical GPU or GPUI comparison',cases=results),indent=2))
print((p/'summary.json').read_text())
assert all(r['pass_'] for r in results)
