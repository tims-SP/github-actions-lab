import csv, math, pathlib, sys, statistics, json
d=pathlib.Path(sys.argv[2]); d.mkdir(exist_ok=True)
names=['opacity','multiply','screen','content_blur','backdrop_blur','clip','mask','animation']
if sys.argv[1]=='generate':
    with open(d/'frames.csv','w') as f:
        f.write('case,frame,angle,scale,tx,ty,opacity\n')
        for c in names:
            for i in range(48):
                a=.38*math.sin(i*.15); s=.90+.12*math.sin(i*.21)
                target_x=64+9*math.sin(i*.19);target_y=64+7*math.cos(i*.12)
                tx=target_x-s*56*(math.cos(a)-math.sin(a));ty=target_y-s*56*(math.cos(a)+math.sin(a))
                f.write(f'{c},{i},{a:.8f},{s:.8f},{tx:.8f},{ty:.8f},{.55+.4*math.sin(i*.17)**2:.8f}\n')
    (d/'mask.a8').write_bytes(bytes(round(255*x/63) for y in range(64) for x in range(64)))
    sys.exit()
W=128; B=W*W*4
summary={}; failed=[]
def quant(a,p):
    a=sorted(a);return a[max(0,math.ceil(p*len(a))-1)]
def pix(im,x,y):return tuple(im[(y*W+x)*4:(y*W+x)*4+3])
def near(im,x,y,c,tol=7):return max(abs(a-b) for a,b in zip(pix(im,x,y),c))<=tol
def check(c,im,f):
    if c=='opacity':return near(im,24,24,(128,0,0)) and near(im,48,48,(0,0,128))
    if c=='multiply':return near(im,48,48,(100,78,47),10) and near(im,5,5,(200,100,50))
    if c=='screen':return near(im,48,48,(228,222,243),10) and near(im,5,5,(200,100,50))
    if c=='content_blur':return pix(im,48,56)[0]>100 and pix(im,65,56)[0]>5 and near(im,104,56,(255,255,255)) and near(im,90,56,(0,0,0))
    if c=='backdrop_blur':return min(pix(im,64,64)[::2])>12 and near(im,10,10,(255,0,0)) and near(im,110,64,(0,0,255))
    if c=='clip':return near(im,16,16,(0,0,0)) and near(im,40,25,(255,0,0)) and near(im,48,48,(0,0,255))
    if c=='mask':return near(im,32,64,(0,0,0)) and near(im,63,64,(125,125,125),10) and near(im,95,64,(255,255,255))
    if c=='animation':
        return max(im[0::4])>80 and max(im[2::4])>80
for engine in ['native','flutter','lvgl']:
    if not (d/(engine+'.csv')).exists() or not (d/(engine+'.rgba')).exists():
        failed.append(engine+':missing');continue
    rows=list(csv.DictReader(open(d/(engine+'.csv')))); images=(d/(engine+'.rgba')).read_bytes()
    if len(images)!=len(names)*48*B:failed.append(engine+':size');continue
    summary[engine]={}
    ref=(d/'native.rgba').read_bytes() if engine!='native' and (d/'native.rgba').exists() else None
    for k,c in enumerate(names):
        a=[r for r in rows if r['case']==c and int(r['frame'])>=8]
        imgs=[images[(k*48+f)*B:(k*48+f+1)*B] for f in range(48)]
        ok=sum(bool(check(c,img,f)) for f,img in enumerate(imgs))
        if c=='animation' and len(set(imgs))<30:ok=0
        if ok!=48:failed.append(f'{engine}:{c}:{ok}/48')
        t=[float(x['record_ms'])+float(x['render_ms']) for x in a]
        res={'pixel_pass':ok,'p50_ms':round(statistics.median(t),5),'p95_ms':round(quant(t,.95),5),'rss_kib':max(int(x['rss_kib']) for x in a),'readback_p50_ms':round(statistics.median(float(x['readback_ms']) for x in a),5),'unique_frames':len(set(imgs)), 'serial_capture_fps':round(1000*len(a)/sum(float(x['record_ms'])+float(x['render_ms'])+float(x['readback_ms']) for x in a),1)}
        if ref and len(ref)==len(images):
            mae=[]; mx=[]
            for f in range(48):
                other=ref[(k*48+f)*B:(k*48+f+1)*B]
                diff=[abs(v-u) for v,u in zip(imgs[f],other)];mae.append(sum(diff)/B*4/3);mx.append(max(diff))
            res['native_rgb_mae_max']=round(max(mae),4);res['native_max_error']=max(mx)
        for field in ['targets_created','targets_reused','blur_passes','backdrop_captures','scene_child_builds','filter_taps','adapter_written_bytes','decoder_opens','aliases']:
            if field in a[0]:res['warm_'+field]=sum(int(x[field]) for x in a)
        if 'pool_bytes' in a[0]:res['pool_bytes']=max(int(x['pool_bytes']) for x in a)
        cold=[r for r in rows if r['case']==c and int(r['frame'])==0]
        if cold:res['cold_record_ms']=float(cold[0]['record_ms']);res['cold_filter_taps']=int(cold[0].get('filter_taps',0));res['cold_adapter_written_bytes']=int(cold[0].get('adapter_written_bytes',0))
        summary[engine][c]=res;print('RESULT',engine,c,json.dumps(res),flush=True)
(d/'summary.json').write_text(json.dumps({'results':summary,'failed':failed},indent=2))
print('FAILED',failed,flush=True)
assert not failed
