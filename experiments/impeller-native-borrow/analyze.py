import json,csv,pathlib,math,statistics,re,sys
p=pathlib.Path(sys.argv[1]);preflight=sys.argv[2]=='preflight';smoke=sys.argv[2]=='smoke';group='smoke' if smoke else 'perf';result=[]
def q(a,z):return sorted(a)[max(0,math.ceil(len(a)*z)-1)]
modes=['packed_copy','raw_copy'] if preflight else ['raw_borrow','raw_direct'] if smoke else ['packed_copy','raw_copy','raw_borrow','raw_direct']
cases=[(800,480,64),(1920,1080,4096)] if preflight or smoke else [(w,h,n) for w,h in [(800,480),(1280,720),(1920,1080)] for n in (64,512,4096)]
for w,h,n in cases:
 for mode in modes:
  d=p/group/mode;i=f'{w}-{h}-{n}';x=json.loads((d/f'direct-{i}.json').read_text());a=list(csv.DictReader((d/f'present-{i}.csv').open()));log=(d/f'{i}.log').read_text()
  assert len(a)==210 and x['submits']==210 and x['gpu_completed']==210 and x['consumer_completed']==210 and x['draws']==210, (mode,i,x)
  assert f'rect_centers={n}/{n} failures=0' in (d/f'pixels-{i}.log').read_text()
  assert 'P2_CLEAN_SHUTDOWN' in log and 'Using the Impeller rendering backend (VulkanSDF)' in log and 'ENGINE_MODE AOT' in log
  assert not re.search(r'Validation Error|SYNC-HAZARD|VUID-[A-Za-z]|VK_FAIL|EGL_FAIL|ENGINE_FAIL|TRACE_FAIL|WATCHDOG',log,re.I)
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
    # Impeller prewarms depth RenderPass objects asynchronously. Their creation is not execution.
    # Exact executed swapchain/offscreen pass counts and zero copy calls above/below are the relevant gates.
    assert not any(x.get(k,0) for k in ('gpu_copy_buffer_calls','gpu_copy_image_calls','gpu_blit_calls','gpu_copy_buffer_image_calls','gpu_readback_calls','gpu_update_calls')),(mode,i,x)
  else:
    assert x['direct_acquires']==0 and x['direct_presents']==0 and x['canvas_compositions']==210 and x['offscreen_textures']==4 and x['offscreen_renderpasses']>=210 and x['swapchain_renderpasses']>=210 and x['reported']>=210,(mode,i,x)
  t=[int(z['present_ns']) for z in a[30:]]
  r={k:x[k] for k in x if k not in ('rss','frame_us','encode_us','submit_us','gpu_complete_us')}
  r.update(fps=(len(t)-1)*1e9/(t[-1]-t[0]),p99_present_interval_ms=q([(b-a)/1e6 for a,b in zip(t,t[1:])],.99),peak_mib=x['peak_rss']/2**20,encode_p50_ms=statistics.median(x['encode_us'])/1000,submit_p50_ms=statistics.median(x['submit_us'])/1000,frame_p99_ms=q(x['frame_us'],.99)/1000)
  result.append(r);print('RAW_RESULT',json.dumps(r))
if not preflight:
 for w,h,n in cases:
  d=p/group/'gpui_native';i=f'{w}-{h}-{n}';x=json.loads((d/f'direct-{i}.json').read_text());a=list(csv.DictReader((d/f'present-{i}.csv').open()));log=(d/f'{i}.log').read_text()
  assert len(a)==210 and x['submits']==210 and x['geometry_builds']==1 and x['layout_passes']==0 and x['scene_bytes']==(n+1)*160
  assert f'rect_centers={n}/{n} failures=0' in (d/f'pixels-{i}.log').read_text()
  assert 'GPUI_NATIVE_CLEAN_SHUTDOWN' in log and 'Vulkan' in x['adapter'] and 'llvmpipe' in x['adapter'].lower()
  assert not re.search(r'Validation Error|SYNC-HAZARD|VUID-[A-Za-z]|device lost|panicked',log,re.I)
  assert x['native_upload_bytes_total']==x['scene_bytes']*210 and x['renderpasses']==210 and x['failed_draws']==0,(i,x)
  t=[int(z['present_ns']) for z in a[30:]]
  r={k:x[k] for k in x if k not in ('rss','update_ns','draw_present_ns')}
  r.update(fps=(len(t)-1)*1e9/(t[-1]-t[0]),p99_present_interval_ms=q([(b-a)/1e6 for a,b in zip(t,t[1:])],.99),peak_mib=x['peak_rss']/2**20,scene_update_p50_ms=statistics.median(x['update_ns'][30:])/1e6,draw_present_p99_ms=q(x['draw_present_ns'][30:],.99)/1e6,frame_p99_ms=q([a+b for a,b in zip(x['update_ns'][30:],x['draw_present_ns'][30:])],.99)/1e6)
  result.append(r);print('NATIVE_RESULT',json.dumps(r))
assert len(result)==len(cases)*(len(modes)+(0 if preflight else 1))
(p/('smoke-summary.json' if smoke else 'summary.json')).write_text(json.dumps(result,indent=2));print('RAW_PASS',len(result),len(result)*180,'timed frames')
