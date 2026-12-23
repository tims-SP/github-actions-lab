"""Independent geometry/interior oracle. Exclude 2px AA/filter boundary; not a performance pair."""
import json,pathlib,sys
import numpy as np
p=pathlib.Path(sys.argv[1]); Y,X=np.indices((128,128),dtype=float);X+=.5;Y+=.5
results=[]
for name in ["upright","rotate","rotate_back","rounded","multiply","screen","normal"]:
    expected=np.zeros((128,128,4),dtype=np.uint8);expected[:,:,3]=255
    check=np.ones((128,128),dtype=bool)
    def paint_box(x0,y0,x1,y1,color,x=X,y=Y):
        mask=(x>=x0)&(x<x1)&(y>=y0)&(y<y1)
        expected[mask]=color
        near=((x>=x0-2)&(x<x1+2)&(y>=y0-2)&(y<y1+2))&~((x>=x0+2)&(x<x1-2)&(y>=y0+2)&(y<y1-2))
        check[near]=False
    if name in ("upright","rotate","rotate_back"):
        x,y=(X,Y) if name=="upright" else ((64+(Y-64),64-(X-64)) if name=="rotate" else (64-(Y-64),64+(X-64)))
        paint_box(40,48,56,56,[255,0,0,255],x,y)
        paint_box(72,72,80,88,[0,0,255,255],x,y)
    elif name=="rounded":
        dx=np.maximum(np.abs(X-64)-16,0);dy=np.maximum(np.abs(Y-64)-16,0)
        d=np.hypot(dx,dy)-16;expected[d<0]=[255,0,0,255];check[np.abs(d)<=2]=False
    else:
        expected[:]=[255,0,0,255]
        paint_box(32,32,96,96,{"multiply":[0,0,0,255],"screen":[255,0,255,255],"normal":[0,0,255,255]}[name])
    got=np.frombuffer((p/(name+".rgba")).read_bytes(),dtype=np.uint8).reshape(128,128,4)
    diff=np.abs(got.astype(np.int16)-expected.astype(np.int16))
    bad=int(np.any(diff[check]>2,axis=-1).sum());alpha_bad=int((got[:,:,3]!=255).sum())
    results.append(dict(case=name,checked=int(check.sum()),bad=bad,alpha_bad=alpha_bad,max_error=int(diff[check].max()),passed=bad==0 and alpha_bad==0))
status="pass" if all(r["passed"] for r in results) else "fail"
summary=dict(status=status,scope="Rune-only offscreen software Vulkan; interior geometry and opaque blend primary colors",cases=results)
(p/"summary.json").write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2));assert status=="pass"
