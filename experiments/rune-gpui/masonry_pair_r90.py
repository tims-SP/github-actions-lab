"""R90: application-managed virtual masonry, predecoded images, actual offscreen readback."""
import json, pathlib, subprocess, shutil, sys, traceback
ROOT=pathlib.Path.cwd()
SRC=ROOT/'experiments/rune-gpui'
OUT=ROOT/'evidence'
WORK=ROOT/'engine-work'
OUT.mkdir(exist_ok=True); WORK.mkdir(exist_ok=True)
pins=json.loads((SRC/'pins.json').read_text())
W,H=256,240
offsets=[0,37,179,1000,20000,179,0]
colors=[(255,0,0),(0,255,0),(0,0,255),(255,255,0),(0,255,255),(255,0,255)]
def cmd(args,cwd,log):
    with log.open('a') as f:
        subprocess.run(args,cwd=cwd,stdout=f,stderr=subprocess.STDOUT,check=True)
def oracle(off):
    result=[(0,0,0,255)]*(W*H)
    mask=[True]*(W*H)
    cols=[4,4,4]; count=0
    for i in range(10000):
        col=min(range(3),key=lambda k:(cols[k],k))
        height=40+(i*17%9)*8; top=cols[col]-off; left=4+84*col
        cols[col]+=height+4
        if top>=H or top+height<=0: continue
        count+=1
        for y in range(max(top,0),min(top+height,H)):
            for x in range(left,left+80):
                u=x-left; v=y-top; ix=y*W+x
                result[ix]=(*colors[(i+u//20+v//12)%6],255)
                if u<2 or u>=78 or v<2 or v>=height-2 or u%20 in (0,1,18,19) or v%12 in (0,1,10,11): mask[ix]=False
    return result,mask,count
def verify(d):
    rows=[]
    for stage,off in enumerate(offsets):
        raw=(d/f'{stage}.rgba').read_bytes()
        assert len(raw)==W*H*4, (stage,len(raw))
        expected,mask,count=oracle(off)
        errors=[]; maximum=0; checked=0
        for i,expected_pixel in enumerate(expected):
            if not mask[i]:continue
            checked+=1
            actual=raw[i*4:i*4+4]
            err=max(abs(a-b) for a,b in zip(actual,expected_pixel))
            maximum=max(maximum,err)
            if err>2 or actual[3]!=255:errors.append([i%W,i//W,list(actual),list(expected_pixel)])
        rows.append(dict(stage=stage,offset=off,visible=count,checked=checked,max_error=maximum,bad=len(errors),examples=errors[:8]))
    (d/'oracle.json').write_text(json.dumps(rows,indent=2))
    assert all(r['bad']==0 for r in rows),rows
    return rows
def run(engine):
    d=OUT/engine; d.mkdir(exist_ok=True)
    source=WORK/engine; source.mkdir(exist_ok=True)
    p=pins[engine]; log=d/'build.log'
    cmd(['git','init'],source,log)
    cmd(['git','fetch','--depth=1',p['repo'],p['sha']],source,log)
    cmd(['git','checkout','--detach','FETCH_HEAD'],source,log)
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=source,text=True).strip()==p['sha']
    (d/'upstream-sha.txt').write_text(p['sha'])
    fixture=WORK/(engine+'-fixture'); (fixture/'src').mkdir(parents=True,exist_ok=True)
    shutil.copyfile(source/'Cargo.lock',fixture/'Cargo.lock')
    shutil.copyfile(SRC/'masonry_common_r90.rs',fixture/'src/masonry.rs')
    shutil.copyfile(SRC/f'{engine}_masonry_r90.rs',fixture/'src/main.rs')
    deps={'rune':'rune = {path="../rune/crates/rune",default-features=false,features=["full-runtime","text-full","retained-paint","tooling"]}\n',
          'gpui':'gpui = {path="../gpui/crates/gpui",features=["test-support"]}\ngpui_platform = {path="../gpui/crates/gpui_platform",features=["test-support"]}\nimage="0.25.1"\nsmallvec="1.6"\n'}[engine]
    (fixture/'Cargo.toml').write_text('[package]\nname="masonry-fixture"\nversion="0.1.0"\nedition="2024"\n[dependencies]\n'+deps+'[profile.release]\nopt-level=3\ncodegen-units=16\nlto=false\n')
    cmd(['cargo','+1.99.1','build','--release','-j','2'],fixture,log)
    shutil.copyfile(fixture/'Cargo.lock',d/'Cargo.lock')
    cmd([str(fixture/'target/release/masonry-fixture'),str(d)],fixture,d/'run.log')
    cmd(['git','diff','--exit-code'],source,log)
    return verify(d)
summary={}
for engine in ('rune','gpui'):
    try: summary[engine]={'status':'pass','rows':run(engine)}
    except Exception as exc:
        traceback.print_exc(); summary[engine]={'status':'fail','error':str(exc)}
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2))
print(json.dumps(summary,indent=2))
sys.exit(0 if all(s['status']=='pass' for s in summary.values()) else 1)
