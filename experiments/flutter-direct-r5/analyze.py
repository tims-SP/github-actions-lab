import json,pathlib,statistics,math,sys
p=pathlib.Path(sys.argv[1]);results=[]
def q(a,z):return sorted(a)[math.ceil(len(a)*z)-1]
for w,h in [(800,480),(1280,720),(1920,1080)]:
 for n in [64,512,4096]:
  x=json.loads((p/f'direct-{w}-{h}-{n}.json').read_text());t=x['timings'];assert len(t)==180 and x['submitted']==210 and x['reported']>=180
  assert x['geometry_builds']==1 and x['widget_layout_passes']==0 and x['explicit_frame_readback_bytes']==0 and x['explicit_frame_copy_bytes']==0
  assert f'rect_centers={n}/{n} failures=0' in (p/f'pixels-{w}-{h}-{n}.log').read_text()
  frames=[z['finish_us'] for z in t];vsync=[z['vsync_us'] for z in t]
  assert frames[-1]>frames[0] and all(a<=b for a,b in zip(frames,frames[1:]))
  intervals=[(b-a)/1000 for a,b in zip(frames,frames[1:])];vinterval=[(b-a)/1000 for a,b in zip(vsync,vsync[1:])]
  out={'resolution':f'{w}x{h}','primitives':n,'samples':len(t),'submitted':x['submitted'],'reported':x['reported'],'raster_completion_fps':(len(t)-1)*1e6/(frames[-1]-frames[0]),'p99_completion_interval_ms':q(intervals,.99),'vsync_interval_p50_ms':statistics.median(vinterval),'raster_p50_ms':statistics.median([z['raster_us'] for z in t])/1000,'raster_p99_ms':q([z['raster_us'] for z in t],.99)/1000,'total_span_p99_ms':q([z['total_us'] for z in t],.99)/1000,'record_p50_ms':statistics.median(x['record_us'])/1000,'record_p99_ms':q(x['record_us'],.99)/1000,'rss_start_mib':x['rss_start']/2**20,'rss_end_mib':x['rss_end']/2**20,'peak_rss_mib':x['peak_rss']/2**20,'raster_over_16_67_ms_pct':100*sum(z['raster_us']>16667 for z in t)/len(t),'visual_rect_centers':n}
  results.append(out);print('DIRECT_RESULT',json.dumps(out))
(p/'summary.json').write_text(json.dumps(results,indent=2));print('DIRECT_PASS',len(results),sum(x['samples'] for x in results),sum(x['visual_rect_centers'] for x in results))
