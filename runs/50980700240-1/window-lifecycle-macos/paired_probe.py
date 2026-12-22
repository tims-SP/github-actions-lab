import json, pathlib, subprocess, sys, time
import Quartz as Q
import ApplicationServices as AX
from AppKit import NSRunningApplication
from PIL import Image
out=pathlib.Path(sys.argv[1])
def owned(pid, onscreen=False):
    flags=Q.kCGWindowListOptionOnScreenOnly if onscreen else Q.kCGWindowListOptionAll
    return [w for w in (Q.CGWindowListCopyWindowInfo(flags,Q.kCGNullWindowID) or [])
            if int(w.get('kCGWindowOwnerPID',-1))==pid and int(w.get('kCGWindowLayer',-1))==0]
def wid(w): return int(w['kCGWindowNumber'])
def describe(w):
    return {'id':wid(w),'bounds':dict(w['kCGWindowBounds']),'name':str(w.get('kCGWindowName',''))}
def capture(w,p):
    subprocess.run(['screencapture','-x','-o','-l',str(wid(w)),str(p)],check=True,timeout=15)
    with Image.open(p) as im:
        im=im.convert('RGB')
        x,y=im.width//2,im.height//2
        pix=list(im.crop((x-5,y-5,x+6,y+6)).getdata())
        return {**describe(w),'capture_size':list(im.size),'center_rgb':[round(sum(c[i] for c in pix)/len(pix)) for i in range(3)]}
def matches(a,b): return max(abs(x-y) for x,y in zip(a,b))<=25
def axget(el,key):
    err,val=AX.AXUIElementCopyAttributeValue(el,key,None)
    assert err==0,('AX get',key,err)
    return val
def axaction(el,key):
    err=AX.AXUIElementPerformAction(el,key)
    assert err==0,('AX action',key,err)
def axwindow(pid,role):
    app=AX.AXUIElementCreateApplication(pid)
    rows=axget(app,AX.kAXWindowsAttribute)
    found=[w for w in rows if str(axget(w,AX.kAXTitleAttribute))=='Lab '+role]
    assert len(found)==1,('AX title match',role,len(found))
    return found[0]
def click(x,y):
    for kind in (Q.kCGEventLeftMouseDown,Q.kCGEventLeftMouseUp):
        ev=Q.CGEventCreateMouseEvent(None,kind,(x,y),Q.kCGMouseButtonLeft)
        assert ev is not None
        Q.CGEventPost(Q.kCGHIDEventTap,ev)
        time.sleep(.1)
def trial(engine):
    path=out/engine/'trial-0';path.mkdir()
    r={'engine':engine,'status':'fail','stages':[],'window_observations':[],'capture_errors':[]}
    proc=None
    try:
        with (path/'native.log').open('w') as log:
            proc=subprocess.Popen([(out/engine/'executable.txt').read_text().strip()],stdout=log,stderr=subprocess.STDOUT,cwd=str(path))
            expected={'A':[255,0,0],'B':[0,0,255]}
            ids={}
            deadline=time.monotonic()+60
            activated=False
            while time.monotonic()<deadline:
                assert proc.poll() is None,('early exit',proc.returncode)
                rows=owned(proc.pid,True)
                r['window_observations'].append([describe(w) for w in rows])
                candidates=[w for w in rows if 470<=w['kCGWindowBounds']['Width']<=490 and 430<=w['kCGWindowBounds']['Height']<=480]
                if len(candidates)==2:
                    try:
                        caps=[capture(w,path/('ready-'+str(i)+'.png')) for i,w in enumerate(candidates)]
                        ids={role:c['id'] for role,color in expected.items() for c in caps if matches(c['center_rgb'],color)}
                        if len(ids)==2 and len(set(ids.values()))==2: break
                    except (OSError,subprocess.SubprocessError) as exc:
                        r['capture_errors'].append(repr(exc))
                if not activated and deadline-time.monotonic()<55:
                    app=NSRunningApplication.runningApplicationWithProcessIdentifier_(proc.pid)
                    if app is not None: app.activateWithOptions_(1<<1)
                    activated=True
                time.sleep(.25)
            assert len(ids)==2 and len(set(ids.values()))==2,'ready windows missing'
            r['ids']=dict(ids)
            r['ax_trusted']=bool(AX.AXIsProcessTrusted())
            r['post_event_access']=bool(Q.CGPreflightPostEventAccess())
            def current(role):
                rows=[w for w in owned(proc.pid,True) if wid(w)==ids[role]]
                assert len(rows)==1,('visible window missing',role)
                return rows[0]
            def events():
                return [line.split('LAB_EVENT ',1)[1].strip() for line in (path/'native.log').read_text(errors='replace').splitlines() if 'LAB_EVENT ' in line]
            def observe(stage):
                assert proc.poll() is None,('app exited',proc.returncode)
                rows={role:capture(current(role),path/(stage+'-'+role+'.png')) for role in ids}
                r['stages'].append({'stage':stage,'windows':rows,'expected':dict(expected)})
                assert all(matches(rows[k]['center_rgb'],expected[k]) for k in ids),('color mismatch',stage,rows,expected)
            observed=[]
            def toggle(role,on,stage):
                axaction(axwindow(proc.pid,role),AX.kAXRaiseAction)
                time.sleep(.3)
                w=current(role);b=w['kCGWindowBounds'];x=b['X']+b['Width']/2;y=b['Y']+b['Height']/2
                rows=owned(proc.pid,True)
                # CGWindowList returns front-to-back; require target first among overlapping app windows.
                overlapping=[wid(z) for z in rows if z['kCGWindowBounds']['X']<=x<z['kCGWindowBounds']['X']+z['kCGWindowBounds']['Width'] and z['kCGWindowBounds']['Y']<=y<z['kCGWindowBounds']['Y']+z['kCGWindowBounds']['Height']]
                assert overlapping and overlapping[0]==ids[role],('raise did not expose target',role,overlapping)
                click(x,y)
                observed.append(role+' '+str(on).lower())
                deadline=time.monotonic()+5
                while events()!=observed and time.monotonic()<deadline: time.sleep(.1)
                r['events']=events()
                assert r['events']==observed,('event mismatch',r['events'],observed)
                expected[role]=([0,255,0] if on else [255,0,0]) if role=='A' else ([255,255,0] if on else [0,0,255])
                time.sleep(.3)
                observe(stage)
            observe('baseline')
            app=NSRunningApplication.runningApplicationWithProcessIdentifier_(proc.pid)
            assert app is not None
            app.activateWithOptions_(1<<1)
            assert r['ax_trusted'] and r['post_event_access'],'runner AX or event permission unavailable'
            toggle('A',True,'click-A-on')
            toggle('B',True,'click-B-on')
            toggle('A',False,'click-A-off')
            toggle('B',False,'click-B-off')
            closed=ids['A']
            axaction(axget(axwindow(proc.pid,'A'),AX.kAXCloseButtonAttribute),AX.kAXPressAction)
            deadline=time.monotonic()+10
            while any(wid(w)==closed for w in owned(proc.pid)) and time.monotonic()<deadline: time.sleep(.1)
            r['closed_A_removed']=not any(wid(w)==closed for w in owned(proc.pid))
            assert r['closed_A_removed'],'closed A remains in Quartz window list'
            del ids['A'];del expected['A']
            observe('after-close-A')
            toggle('B',True,'survivor-B-on')
            toggle('B',False,'survivor-B-off')
            assert events()==observed
            r['status']='pass'
    except Exception as e:
        r['error']=repr(e)
    finally:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try: proc.wait(timeout=5)
            except subprocess.TimeoutExpired: proc.kill();proc.wait()
        (path/'result.json').write_text(json.dumps(r,indent=2))
    return r
results=[]
scope='Same hosted macOS runner and R60 public two-window fixture, named windows for AX targeting. Native CG mouse events, AXRaise/close button AXPress, independent captured colors, exact event order, removal of A from Quartz and continued B input. Outer bounds recorded, no equal client area, timing, GPU or security claim. Permission failure is an environment limitation.'
for engine in ['rune','gpui']:
    row=trial(engine);results.append(row)
    (out/'paired.json').write_text(json.dumps({'scope':scope,'results':results},indent=2))
    print(engine,row['status'],row.get('error',''),flush=True)
assert all(r['status']=='pass' for r in results),'see paired.json'
