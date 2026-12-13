import csv,json,pathlib,statistics,math,sys,re
p=pathlib.Path(sys.argv[1]);out=[]
def q(a,z):return sorted(a)[math.ceil(len(a)*z)-1]
for w,h in [(800,480),(1280,720),(1920,1080)]:
 for n in [64,512,4096]:
  for api in ['gles','vulkan']:
   d=p/'perf'/api;id=f'{w}-{h}-{n}';x=json.loads((d/f'direct-{id}.json').read_text());t=x['timings'];a=list(csv.DictReader((d/f'present-{id}.csv').open()))
   assert len(a)==210 and len(t)==180 and x['submitted']==210 and x['reported']==210
   assert x['geometry_builds']==1 and x['widget_layout_passes']==0 and x['explicit_frame_copy_bytes']==0 and x['explicit_frame_readback_bytes']==0
   assert f'rect_centers={n}/{n} failures=0' in (d/f'pixels-{id}.log').read_text()
   log=(d/f'{id}.log').read_text()
   assert 'P2_CLEAN_SHUTDOWN' in log and not re.search(r'Validation Error|VUID-[A-Za-z]|VK_FAIL|EGL_FAIL|ENGINE_FAIL',log,re.I)
   assert re.search(r'Using the Impeller rendering backend \((Vulkan|OpenGLES)SDF\)',log),log
   results=a[30:];ps=[int(z['present_ns']) for z in results];interval=[(b-a)/1e6 for a,b in zip(ps,ps[1:])];fps=(len(ps)-1)*1e9/(ps[-1]-ps[0])
   out.append(dict(api=api,resolution=f'{w}x{h}',primitives=n,mode=(p/'engine-mode.txt').read_text().strip(),present_fps=fps,p99_present_interval_ms=q(interval,.99),raster_p50_ms=statistics.median(z['raster_us'] for z in t)/1000,raster_p99_ms=q([z['raster_us'] for z in t],.99)/1000,total_span_p99_ms=q([z['total_us'] for z in t],.99)/1000,record_p50_ms=statistics.median(x['record_us'])/1000,p99_present_call_ms=q([int(z['present_call_ns'])/1e6 for z in results],.99),p99_acquire_wait_ms=q([int(z['acquire_wait_ns'])/1e6 for z in results],.99),rss_end_mib=x['rss_end']/2**20,peak_rss_mib=x['peak_rss']/2**20,deadline_raster_miss_pct=100*sum(z['raster_us']>16667 for z in t)/len(t),estimated_60hz_missed_slots_pct=max(0,100*(1-fps/60)),engine_queue_idle_before_shutdown=int(re.search(r'P2_ENGINE_QUEUE_IDLE_BEFORE_SHUTDOWN (\d+)',log)[1]),explicit_host_queue_idle_per_frame=0,engine_submits_before_shutdown=int(re.search(r'ENGINE_SUBMITS (\d+) GIPA',log)[1]),engine_device_idle_before_shutdown=int(re.search(r'ENGINE_DEVICE_IDLE (\d+) ENGINE_SUBMITS',log)[1]),p99_native_present_ms=q([int(z['native_present_ns'])/1e6 for z in results],.99),p99_transition_ms=q([int(z['transition_ns'])/1e6 for z in results],.99),p99_submit_ms=q([int(z['submit_ns'])/1e6 for z in results],.99),p99_lock_wait_ms=q([int(z['lock_wait_ns'])/1e6 for z in results],.99)))
   if api=='vulkan':assert out[-1]['engine_submits_before_shutdown']>0
   print('P2_RESULT',json.dumps(out[-1]))
assert len(out)==18
(p/'summary.json').write_text(json.dumps(out,indent=2));print('P2_PASS',len(out),len(out)*180,'timed frames')
