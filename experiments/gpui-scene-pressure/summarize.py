import csv,json,sys,statistics,math, pathlib
p=pathlib.Path(sys.argv[1])
def rows(name):return list(csv.DictReader(open(p/name)))
def quant(a,q):
 a=sorted(a);return a[min(len(a)-1,math.ceil(q*len(a))-1)]
def stats(a):return {k:round(v,4) for k,v in zip(('p50','p95','p99','mean'),(statistics.median(a),quant(a,.95),quant(a,.99),statistics.mean(a)))}
n=rows('native.csv');l=rows('lvgl.csv');f=rows('flutter.csv');cases=list(dict.fromkeys(x['case'] for x in n));assert len(cases)==9
out={}
for c in cases:
 ns=[x for x in n if x['case']==c];ls=[x for x in l if x['case']==c];fs=[x for x in f if x['case']==c];assert len(ns)==len(ls)==len(fs)==60,(c,len(ns),len(ls),len(fs))
 def column(xs,k):return [float(x[k]) for x in xs]
 r={}
 r['native_render_wait_ms']=stats(column(ns,'render_wait_ms'))
 r['native_scene_ms']=stats(column(ns,'scene_ms'))
 r['shared_layout_ms']=stats(column(ns,'layout_ms'))
 r['native_total_ms']=stats([sum(float(x[k]) for k in ['layout_ms','scene_ms','render_wait_ms']) for x in ns])
 r['lvgl_render_ms']=stats(column(ls,'render_ms'))
 r['flutter_prepare_record_raster_ms']=stats([sum(float(x[k]) for k in ['prepare_ms','record_ms','raster_complete_ms']) for x in fs])
 r['flutter_raster_ms']=stats(column(fs,'raster_complete_ms'))
 for k in ['atlas_staging_bytes','atlas_upload_bytes','atlas_upload_calls','buffer_upload_bytes','cache_requests','raster_calls','path_binnings']:r['native_'+k+'_total']=int(sum(column(ns,k)))
 for k in ['decoder_opens','source_aliases','source_copy_calls','source_copy_bytes']:r['lvgl_'+k+'_total']=int(sum(column(ls,k)))
 r['flutter_asset_imports_total']=int(sum(column(fs,'asset_imports')))
 r['flutter_command_input_bytes_total']=int(sum(column(fs,'command_input_bytes')))
 assert r['native_raster_calls_total']==0 and r['native_atlas_upload_bytes_total']==0
 assert r['lvgl_source_aliases_total']==r['lvgl_decoder_opens_total']>0 and r['lvgl_source_copy_calls_total']==0
 assert r['flutter_asset_imports_total']==0
 a=(p/f'native-{c}.rgba').read_bytes()[::4]
 for bname in ['lvgl','flutter']:
  b=(p/f'{bname}-{c}.rgba').read_bytes()[::4];assert len(a)==len(b)==1024*768
  union=sum(x>8 or y>8 for x,y in zip(a,b));inter=sum(x>8 and y>8 for x,y in zip(a,b));assert union>0
  iou=inter/union
  mae=sum(abs(x-y) for x,y in zip(a,b))/len(a)
  r[bname+'_coverage_iou']=round(iou,5);r[bname+'_frame_mae']=round(mae,5)
  assert iou>=.85,(c,bname,iou)
 out[c]=r
 print(c,json.dumps(r,separators=(',',':')))
(p/'summary.json').write_text(json.dumps(out,indent=2))
print('ALL 9 CASES, 540 MEASURED FRAMES PER BACKEND, RESOURCE AND OUTPUT GATES PASSED')
