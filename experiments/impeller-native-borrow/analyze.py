import json,csv,pathlib,math,statistics,re,sys
p=pathlib.Path(sys.argv[1]);preflight=sys.argv[2]=='preflight';result=[]
def q(a,z):return sorted(a)[max(0,math.ceil(len(a)*z)-1)]
modes=['packed_copy','raw_copy'] if preflight else ['packed_copy','raw_copy','raw_borrow','raw_direct']
cases=[(800,480,64),(1920,1080,4096)] if preflight else [(w,h,n) for w,h in [(800,480),(1280,720),(1920,1080)] for n in (64,512,4096)]
for w,h,n in cases:
 for mode in modes:
  d=p/'perf'/mode;i=f'{w}-{h}-{n}';x=json.loads((d/f'direct-{i}.json').read_text());a=list(csv.DictReader((d/f'present-{i}.csv').open()));log=(d/f'{i}.log').read_text()
  assert len(a)==210 and x['submits']==210 and x['gpu_completed']==210 and x['consumer_completed']==210 and x['draws']==210, (mode,i,x)
  assert f'rect_centers={n}/{n} failures=0' in (d/f'pixels-{i}.log').read_text()
  assert 'P2_CLEAN_SHUTDOWN' in log and 'Using the Impeller rendering backend (VulkanSDF)' in log and 'ENGINE_MODE AOT' in log
  assert not re.search(r'Validation Error|VUID-[A-Za-z]|VK_FAIL|EGL_FAIL|ENGINE_FAIL|TRACE_FAIL|WATCHDOG',log,re.I)
  assert x['scene_bytes']==(n+1)*160 and x['geometry_builds']==1 and x['layout_passes']==0 and x['frame_geometry_upload']==0
  assert x['peak_rss']<768*2**20
  if mode=='packed_copy':
    assert x['cpu_repacked_bytes']==(n+1)*32 and x['geom_upload_by_flutter']==(n+1)*32 and x['geom_upload_by_native_producer']==0
  elif mode=='raw_copy':
    assert x['cpu_repacked_bytes']==0 and x['geom_upload_by_flutter']==x['scene_bytes'] and x['geom_upload_by_native_producer']==0
  else:
    assert x['same_native_buffer_binds']==210 and x['cpu_repacked_bytes']==0 and x['geom_upload_by_flutter']==0 and x['geom_upload_by_native_producer']==x['scene_bytes'],(mode,i,x)
  if mode=='raw_direct':
    assert x['direct_acquires']==210 and x['direct_presents']==210 and x['canvas_compositions']==0 and x['offscreen_textures']==0 and x['offscreen_renderpasses']==0 and x['swapchain_renderpasses']==210 and 1<=x['swapchain_wrappers']<=8,(mode,i,x)
    assert not any(x[k] for k in ('gpu_copy_buffer_calls','gpu_copy_image_calls','gpu_blit_calls','gpu_copy_buffer_image_calls')),(mode,i,x)
  else:
    assert x['direct_acquires']==0 and x['direct_presents']==0 and x['canvas_compositions']==210 and x['offscreen_textures']==4 and x['offscreen_renderpasses']>=210 and x['swapchain_renderpasses']>=210 and x['reported']>=210,(mode,i,x)
  t=[int(z['present_ns']) for z in a[30:]]
  r={k:x[k] for k in x if k not in ('rss','frame_us','encode_us','submit_us','gpu_complete_us')}
  r.update(fps=(len(t)-1)*1e9/(t[-1]-t[0]),p99_present_interval_ms=q([(b-a)/1e6 for a,b in zip(t,t[1:])],.99),peak_mib=x['peak_rss']/2**20,encode_p50_ms=statistics.median(x['encode_us'])/1000,submit_p50_ms=statistics.median(x['submit_us'])/1000,frame_p99_ms=q(x['frame_us'],.99)/1000)
  result.append(r);print('RAW_RESULT',json.dumps(r))
assert len(result)==len(cases)*len(modes)
(p/'summary.json').write_text(json.dumps(result,indent=2));print('RAW_PASS',len(result),len(result)*180,'timed frames')
