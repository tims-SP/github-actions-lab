import csv,json,math,statistics,sys,pathlib
p=pathlib.Path(sys.argv[1]); allres={}
keys={(w,h,n,fps) for w,h in [(800,480),(1280,720),(1920,1080)] for n in [64,512,4096] for fps in [0,60,120,144]}
def key(x):return tuple(int(x[k]) for k in ['width','height','primitives','target'])
def q(a,t):a=sorted(a);return a[max(0,math.ceil(t*len(a))-1)]
for engine in ('native','flutter','lvgl'):
    rows=list(csv.DictReader(open(p/(engine+'-frames.csv')))); cases=list(csv.DictReader(open(p/(engine+'-cases.csv'))))
    assert len(cases)==len(keys) and set(map(key,cases))==keys,(engine,'missing cases')
    result=[]
    for c in cases:
        w,h,n,fps=key(c); f=[r for r in rows if key(r)==(w,h,n,fps)]
        present=int(c['ack_frames']);slots=int(c['slots']);missed=int(c['missed_slots'])
        assert len(f)==present>0 and len(set(r['slot'] for r in f))==present
        assert all(float(r['frame_ms'])>0 for r in f)
        assert (fps and present+missed==slots) or (not fps and present==slots)
        assert int(c['verified_frames'])>0 and int(c['verified_frames'])==sum(int(r['screen_verified']) for r in f)
        intervals=[(int(b['complete_ns'])-int(a['complete_ns']))/1e6 for a,b in zip(f,f[1:])]
        val={'resolution':f'{w}x{h}','primitives':n,'target_fps':fps,'ack_frames':present,'slots':slots,'actual_fps':float(c['actual_fps']),
        'missed_slot_pct':100*missed/slots,'deadline_miss_pct':100*int(c['deadline_misses'])/present,
        'p50_ms':q([float(r['frame_ms']) for r in f],.5),'p95_ms':q([float(r['frame_ms']) for r in f],.95),'p99_ms':q([float(r['frame_ms']) for r in f],.99),
        'p99_present_interval_ms':q(intervals,.99) if intervals else None,'rss_mib':int(c['rss_kib'])/1024,'peak_rss_mib':int(c['peak_rss_kib'])/1024,
        'verified_frames':int(c['verified_frames']),'common_geometry_builds':int(c['layout_passes']),
        'backend_scene_records':sum(int(r['scene_records']) for r in f),
        'backend_upload_bytes_per_frame':None if engine=='flutter' else statistics.mean(int(r['backend_upload_bytes']) for r in f),
        'explicit_cpu_copy_bytes_per_frame':statistics.mean(int(r['explicit_copy_bytes']) for r in f),
        'gpu_readback_requested_bytes_per_frame':0 if engine=='lvgl' else w*h*4,
        'window_buffer_bytes':int(c['window_buffer_bytes']),'p99_low_sample':len(f)<100}
        for col in ['record_ms','render_ms','readback_ms','copy_ms','present_ms']:
            val[col+'_p50']=statistics.median(float(r[col]) for r in f)
        result.append(val)
        print('R5_RESULT',engine,json.dumps(val),flush=True)
    allres[engine]=result
(p/'summary.json').write_text(json.dumps(allres,indent=2));print('R5_PASS',len(keys)*3,'cases',sum(x['ack_frames'] for a in allres.values() for x in a),'actual X11-acknowledged frames')
