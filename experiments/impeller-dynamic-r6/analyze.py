import csv,json,pathlib,re,math,statistics,sys,hashlib
p=pathlib.Path(sys.argv[1]);smoke=sys.argv[2]=='smoke';group='smoke' if smoke else 'perf';modes=['dyn_full','dyn_dirty','dyn_adaptive','gpui_native'];profiles=['sparse1','contig5','scatter5','contig25','all100','structural']
cases=[(800,480,512,'scatter5'),(1920,1080,4096,'structural')] if smoke else [(w,h,n,profile) for w,h,n in [(800,480,512),(1920,1080,4096)] for profile in profiles]
result=[]
def q(a,z):return sorted(a)[max(0,math.ceil(len(a)*z)-1)]
for w,h,n,profile in cases:
 hashes=set();logical=set();totals={}
 for mode in modes:
  d=p/group/profile/mode;i=f'{w}-{h}-{n}';x=json.loads((d/f'direct-{i}.json').read_text());pres=list(csv.DictReader((d/f'present-{i}.csv').open()));log=(d/f'{i}.log').read_text()
  assert x['profile']==profile and len(pres)==210 and x['submits']==210 and x['layout_passes']==0,(mode,i,profile)
  assert x['geometry_builds']==(5 if profile=='structural' else 1) and x['structural_events']==(4 if profile=='structural' else 0),(mode,i,profile,x)
  assert f'pixels={w*h} failures=0' in (d/f'pixels-{i}.log').read_text()
  assert not re.search(r'Validation Error|SYNC-HAZARD|VUID-[A-Za-z]|TRACE_FAIL|DYN_FAIL|VK_FAIL|ENGINE_FAIL|WATCHDOG|panicked at',log,re.I),(mode,i,profile)
  hashes.add(hashlib.sha256((d/f'expected-{i}.rgb').read_bytes()).hexdigest());logical.add(x['logical_dirty_bytes'])
  t=[int(z['present_ns']) for z in pres[30:]]
  r=dict(mode=mode,profile=profile,w=w,h=h,n=n,fps=(len(t)-1)*1e9/(t[-1]-t[0]),p99_present_interval_ms=q([(b-a)/1e6 for a,b in zip(t,t[1:])],.99),peak_mib=x['peak_rss']/2**20,geometry_builds=x['geometry_builds'],structural_events=x['structural_events'],logical_dirty_bytes=x['logical_dirty_bytes'])
  if mode=='gpui_native':
   assert x['renderpasses']==210 and x['failed_draws']==0 and 'GPUI_NATIVE_CLEAN_SHUTDOWN' in log and 'Vulkan' in x['adapter']
   records=[int(z['records']) for z in pres];written=[int(z['upload_bytes']) for z in pres];assert all(b==a*160 for a,b in zip(records,written))
   assert x['native_upload_bytes_total']==sum(written) and x['native_upload_bytes_measured']==sum(written[30:])
   r.update(copied_bytes_total=sum(written),copied_bytes_measured=sum(written[30:]),full_copy_bytes_measured=sum(written[30:]),scene_mutate_p50_ms=statistics.median(x['update_ns'][30:])/1e6,frame_p99_ms=q([a+b for a,b in zip(x['update_ns'][30:],x['draw_present_ns'][30:])],.99)/1e6)
  else:
   f=[{k:int(v) for k,v in z.items()} for z in csv.DictReader((d/f'dynamic-{i}.csv').open())];assert len(f)==210
   assert x['gpu_completed']==210 and x['consumer_completed']==210 and x['draws']==210 and x['direct_acquires']==210 and x['direct_presents']==210 and x['same_native_buffer_binds']==210
   assert x['offscreen_renderpasses']==0 and x['swapchain_renderpasses']==210 and x['canvas_compositions']==0 and x['offscreen_textures']==0 and x['flutter_geometry_upload_bytes']==0 and x['cpu_repacked_bytes']==0
   assert not any(x[k] for k in ['gpu_copy_buffer_calls','gpu_copy_image_calls','gpu_blit_calls','gpu_copy_buffer_image_calls','gpu_readback_calls','gpu_update_calls'])
   assert re.search(r'DYN_CLEANUP allocs=(\d+) frees=\1 live=0',log) and 'P2_CLEAN_SHUTDOWN' in log
   assert 1<=x['buffer_slots']<=8 and x['dart_buffer_wrappers_created']==x['buffer_allocations'] and x['buffer_allocations']-x['buffer_retirements']<=x['buffer_slots']
   assert sum(z['logical_dirty_bytes'] for z in f)==x['logical_dirty_bytes']
   assert sum(z['fence_checked'] for z in f)==210-len(set(z['slot'] for z in f))
   assert all(z['copied_bytes']<=z['records']*160 and z['capacity']>=z['records']*160 and z['live']<=x['peak_mapped_gpu_bytes'] for z in f)
   assert all(z['verified_bytes']==(z['records']*160 if smoke else 0) for z in f)
   assert all(z['copied_bytes']==(z['records']*160 if z['full_reason'] else z['union_dirty_bytes']) for z in f)
   if mode=='dyn_full':assert all(z['copied_bytes']==z['records']*160 for z in f)
   if mode=='dyn_dirty':assert all(z['full_reason']!=4 for z in f)
   if profile=='structural':assert x['buffer_allocations']>x['buffer_slots'] and x['buffer_retirements']>0 and max(z['records'] for z in f)>n*2 and min(z['records'] for z in f)<n
   else:assert x['buffer_retirements']==0
   m=f[30:]
   r.update(copied_bytes_total=sum(z['copied_bytes'] for z in f),copied_bytes_measured=sum(z['copied_bytes'] for z in m),full_copy_bytes_measured=sum(z['records']*160 for z in m),copy_calls_measured=sum(z['copy_calls'] for z in m),full_updates_measured=sum(z['full_reason']!=0 for z in m),union_dirty_bytes_measured=sum(z['union_dirty_bytes'] for z in m),flush_bytes_measured=sum(z['flush_bytes'] for z in m),scene_mutate_p50_ms=statistics.median(z['mutate_ns'] for z in m)/1e6,copy_p50_ms=statistics.median(z['copy_ns'] for z in m)/1e6,copy_p99_ms=q([z['copy_ns'] for z in m],.99)/1e6,plan_p50_ms=statistics.median(z['plan_ns'] for z in m)/1e6,peak_mapped_gpu_bytes=x['peak_mapped_gpu_bytes'],buffer_allocations=x['buffer_allocations'],buffer_retirements=x['buffer_retirements'],frame_p99_ms=q(x['frame_us'],.99)/1000,buffer_slots=x['buffer_slots'])
  r['saved_geometry_write_pct']=100*(1-r['copied_bytes_measured']/r['full_copy_bytes_measured'])
  totals[mode]=r;result.append(r);print('DYN_RESULT',json.dumps(r))
 assert len(hashes)==1 and len(logical)==1,(w,h,n,profile,hashes,logical)
 assert totals['dyn_full']['copied_bytes_measured']==totals['gpui_native']['copied_bytes_measured'],(w,h,n,profile,totals)
assert len(result)==len(cases)*len(modes)
(p/('smoke-summary.json' if smoke else 'summary.json')).write_text(json.dumps(result,indent=2));print('DYNAMIC_PASS',len(result),180*len(result))
