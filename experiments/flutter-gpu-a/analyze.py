import json,csv,pathlib,math,statistics,re,sys
p=pathlib.Path(sys.argv[1]);result=[]
def q(a,z):return sorted(a)[max(0,math.ceil(len(a)*z)-1)]
def row(api,mode,w,h,n,group):
 d=p/group/api/mode;i=f'{w}-{h}-{n}';x=json.loads((d/f'direct-{i}.json').read_text());a=list(csv.DictReader((d/f'present-{i}.csv').open()));t=x['timings']
 assert x['submitted']==210 and x['reported']>=210 and len(t)==180 and len(a)==210
 assert x['fixture_bytes']==n*32 and x['geometry_builds']==1 and x['widget_layout_passes']==0 and x['explicit_frame_copy_bytes']==0 and x['explicit_frame_readback_bytes']==0
 assert f'rect_centers={n}/{n} failures=0' in (d/f'pixels-{i}.log').read_text()
 log=(d/f'{i}.log').read_text();assert re.search(r'Using the Impeller rendering backend \((Vulkan|OpenGLES)SDF\)',log) and 'P2_CLEAN_SHUTDOWN' in log
 assert not re.search(r'Validation Error|VUID-[A-Za-z]|VK_FAIL|EGL_FAIL|ENGINE_FAIL|GPU completion gate failed',log,re.I)
 if mode.startswith('gpu_'):
  assert x['gpu_draw_calls_total']==210*(2 if mode=='gpu_reuse' else 1) and len(x['gpu_complete_us'])==180
  if mode=='gpu_instance':assert x['cpu_expanded_geometry_bytes']==0 and x['geometry_upload_bytes']==n*32+44 and x['live_uniform_upload_bytes_measured']==0
  if mode=='gpu_batch':assert x['geometry_upload_bytes']==n*144
  assert x['gpu_backing_textures_max']==4 and x['gpu_reuse_backing_textures_max']==(4 if mode=='gpu_reuse' else 0)
  assert x['gpu_consumer_completed_serial']==210 and x['gpu_max_inflight']<=4
  assert x['gpu_texture_budget_bytes']==w*h*4*(8 if mode=='gpu_reuse' else 4)
  assert x['peak_rss']<768*2**20, ('unbounded RSS',x['peak_rss'],api,mode,w,h,n)
  if mode=='gpu_reuse':assert x['gpu_texture_aliases']==4
  if mode=='gpu_live':assert x['live_uniform_upload_bytes_measured']==180*16
 a=a[30:];ps=[int(z['present_ns']) for z in a];interval=[(b-a)/1e6 for a,b in zip(ps,ps[1:])];fps=(len(ps)-1)*1e9/(ps[-1]-ps[0]);r={k:x[k] for k in ['geometry_upload_bytes','precomputed_animation_upload_bytes','cpu_expanded_geometry_bytes','live_uniform_upload_bytes_measured','gpu_backing_textures_max','gpu_reuse_backing_textures_max','gpu_texture_aliases','gpu_texture_budget_bytes','gpu_backpressure_callbacks','gpu_consumer_completed_serial','gpu_max_inflight','canvas_geometry_draw_calls_total','gpu_draw_calls_total','gpu_command_buffers_total']}
 r.update(api=api,variant=mode,resolution=f'{w}x{h}',n=n,group=group,fps=fps,p99_present_interval_ms=q(interval,.99),record_p50_ms=statistics.median(x['record_us'])/1000,record_p99_ms=q(x['record_us'],.99)/1000,raster_p50_ms=statistics.median(z['raster_us'] for z in t)/1000,raster_p99_ms=q([z['raster_us'] for z in t],.99)/1000,total_span_p99_ms=q([z['total_us'] for z in t],.99)/1000,peak_mib=x['peak_rss']/2**20,gpu_encode_p50_ms=statistics.median(x['gpu_encode_ms']) if x['gpu_encode_ms'] else None,gpu_completion_p99_ms=q(x['gpu_complete_us'],.99)/1000 if x['gpu_complete_us'] else None,estimated_60hz_deficit_pct=max(0,100*(1-fps/60)))
 result.append(r);print('A_RESULT',json.dumps(r))
for api in ('gles','vulkan'):
 for w,h in [(800,480),(1280,720),(1920,1080)]:
  for n in (64,512,4096):
   for mode in ('canvas','retained','gpu_batch','gpu_instance'):row(api,mode,w,h,n,'perf')
 for w,h,n in [(800,480,64),(1920,1080,4096)]:
  for mode in ('gpu_live','gpu_reuse'):row(api,mode,w,h,n,'perf')
assert len(result)==80
(p/'summary.json').write_text(json.dumps(result,indent=2));print('A_PASS',len(result),len(result)*180)
