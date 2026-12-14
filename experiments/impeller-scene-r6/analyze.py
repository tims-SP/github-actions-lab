import pathlib,sys,json,csv,math,statistics
root=pathlib.Path(sys.argv[1]); stage=sys.argv[2]
def pct(v,p):return sorted(v)[max(0,math.ceil(len(v)*p)-1)]
def present_metrics(p):
 with p.open() as f: rows=list(csv.DictReader(f))
 assert len(rows)==210,(p,len(rows))
 times=[int(r['present_ns'])/1e6 for r in rows][30:]
 delta=[b-a for a,b in zip(times,times[1:])]
 return {'fps':1000/statistics.mean(delta),'p99_present_ms':pct(delta,.99),'missed_60hz_pct':100*sum(v>25 for v in delta)/len(delta),'p99_interval_ms':pct(delta,.99)}
def pixel(a,b,w,h):
 aa=a.read_bytes();bb=b.read_bytes();assert len(aa)==len(bb)==w*h*3
 bad=0;maxd=0;total=0;first=[]
 for i in range(0,len(aa),3):
  d=[abs(aa[i+j]-bb[i+j]) for j in range(3)];m=max(d);maxd=max(maxd,m);total+=sum(d)
  if m>3:
   bad+=1
   if len(first)<12:first.append({'x':(i//3)%w,'y':(i//3)//w,'native':list(aa[i:i+3]),'flutter':list(bb[i:i+3])})
 return {'pixels':w*h,'bad_pixels':bad,'max_channel_delta':maxd,'mean_abs_delta':total/len(aa),'first_differences':first}
groups=['smoke'] if stage=='smoke' else ['smoke','perf']
results=[]; failures=[]
for group in groups:
 files=sorted((root/group).glob('*/*/gpui_native/direct-*.json'))
 assert len(files)==(4 if group=='smoke' else 8),(group,len(files))
 for p in files:
  variants=['flutter_resource','flutter_ubo'] if json.loads(p.read_text())['kind']=='path' else ['flutter_resource']
  for variant in variants:
   q=p.parent.parent/variant/p.name
   a=json.loads(p.read_text());b=json.loads(q.read_text());w,h,n=a['w'],a['h'],a['n'];kind,profile=a['kind'],a['profile'];identifier=f'{w}-{h}-{n}'
   try:
    assert b['submits']==b['gpu_completed']==b['consumer_completed']==b['direct_presents']==b['direct_acquires']==210
    assert a['submits']==210 and a['failed_draws']==0
    assert b['swapchain_renderpasses']==210 and b['offscreen_renderpasses']==b['atlas_initial_clear_passes']
    assert b['gpu_copy_buffer_calls']==b['gpu_copy_image_calls']==b['gpu_blit_calls']==b['gpu_readback_calls']==b['gpu_update_calls']==b['canvas_compositions']==0
    assert (b['gpu_copy_buffer_image_calls']==b['gpu_copy_regions']==0) if variant=='flutter_ubo' else (0<b['gpu_copy_buffer_image_calls']<=b['gpu_copy_regions'])
    assert b['same_native_buffer_binds']>=b['draws']
    assert b['dart_scene_cpu_copy_bytes']==b['dart_text_shaping_calls']==b['dart_path_binning_calls']==0
    cc=b['producer_counts'];ac=a['producer_counts'];rev=2 if profile=='changed' else 1
    assert cc[0]==ac[0]==rev
    assert cc[:2]==ac[:2] and cc[3:]==ac[3:],(cc,ac)
    if kind=='path':
     assert cc[1]==cc[2]==rev*n and a['native_path_packs']==210*n
     assert b['atlas_gpu_upload_bytes']==0
     if variant=='flutter_ubo':assert b['path_table_gpu_upload_bytes']==0 and b['path_batch_metadata_upload']>0
     else:assert 0<sum(b['native_cpu_copy_by_resource'][2:4])<=b['path_table_gpu_upload_bytes']<=sum(b['native_cpu_copy_by_resource'][2:4])+15*2*rev
    else:
     assert cc[3]==4+(rev-1) and cc[5]>0 and cc[7]>0 and cc[8]>0 and cc[9]>0
     assert b['atlas_gpu_upload_bytes']==cc[6]==a['native_atlas_gpu_upload_bytes']>0 and b['path_table_gpu_upload_bytes']==0
     assert b['phase_uploads'][0]['atlas_bytes']>0
     if rev==2:assert 0<b['phase_uploads'][1]['atlas_bytes']<b['phase_uploads'][0]['atlas_bytes']
    assert len(b['phase_uploads'])==rev
   except AssertionError as e:failures.append(f'{group} {kind} {profile} {identifier} {variant} accounting: {e}')
   rgb=pixel(p.parent/f'actual-{identifier}.rgb',q.parent/f'actual-{identifier}.rgb',w,h)
   if rgb['bad_pixels']:failures.append(f'{group} {kind} {profile} {identifier} {variant} RGB: {rgb}')
   na=present_metrics(p.parent/f'present-{identifier}.csv');fl=present_metrics(q.parent/f'present-{identifier}.csv')
   na.update({'p99_work_ms':pct([(a['update_ns'][i]+a['draw_present_ns'][i])/1e6 for i in range(30,210)],.99),'rss_mib':a['peak_rss']/2**20,'instance_upload':a['native_upload_bytes_total'],'atlas_upload':a['native_atlas_gpu_upload_bytes'],'path_packs':a['native_path_packs']})
   fl.update({'p99_work_ms':pct([x/1000 for x in b['frame_us']],.99),'rss_mib':b['peak_rss']/2**20,'native_buffer_copy':sum(b['native_cpu_copy_by_resource']),'cpu_glyph_staging_copy':b['atlas_gpu_upload_bytes'],'path_table_upload':b['path_table_gpu_upload_bytes'],'atlas_upload':b['atlas_gpu_upload_bytes'],'phase_uploads':b['phase_uploads'],'path_packs':b['producer_counts'][2]})
   row={'variant':variant,'group':group,'kind':kind,'profile':profile,'size':identifier,'pixel':rgb,'native':na,'flutter':fl,'producer_counts':b['producer_counts']}
   results.append(row);print('R6_PAIR',json.dumps(row,separators=(',',':')),flush=True)
(root/f'summary-{stage}.json').write_text(json.dumps({'results':results,'failures':failures},indent=2))
for f in failures:print('FAIL',f)
assert not failures,failures
print('R6_ALL_PASSED',len(results))
