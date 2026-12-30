import gi, json, time, threading, tempfile, pathlib, statistics, ctypes, gc, re
gi.require_version('Gio','2.0')
from gi.repository import Gio, GLib
selected = {
 'File':['new_for_path','get_path','get_basename','query_exists','read','read_async','read_finish','query_info','load_contents','load_contents_async','load_contents_finish'],
 'InputStream':['read_bytes','close','read_bytes_async','read_bytes_finish'],
 'Cancellable':['new','cancel','connect','disconnect','is_cancelled'],
 'FileInfo':['get_size','get_name']}
def info(t):
 i=t.get_interface()
 return {'tag':t.get_tag(),'pointer':t.is_pointer(),'kind':type(i).__name__ if i else None,'name':i.get_namespace()+':'+i.get_name() if i else None,'length_index':t.get_array_length() if t.get_tag()==15 else None}
def k(s):
 return re.sub(r'(?<!^)(?=[A-Z])','-',s).replace('_','-').lower()
def rt(t, transfer, nullable, result):
 tag=t['tag']
 if tag==0 and not t['pointer']: return None
 if tag in {1,2,3,4,5,6,7,8,9,10,11,12,13,14}:
  v={1:'bool',2:'s8',3:'u8',4:'s16',5:'u16',6:'s32',7:'u32',8:'s64',9:'u64',10:'f32',11:'f64',12:'u64',13:'string',14:'list<u8>'}[tag]
 elif tag==16 and t['kind'] in ('ObjectInfo','InterfaceInfo'):
  v=k(t['name'].split(':')[1])
  if result and transfer != 2: raise ValueError('returned native resource ownership needs adapter')
  if not result:
   if transfer!=0: raise ValueError('argument ownership needs adapter')
   v='borrow<'+v+'>'
 else: raise ValueError('nontrivial type: '+str(t['kind'] or tag))
 return 'option<'+v+'>' if nullable else v
rows=[]; declarations=[]; resources=set()
for cls, functions in selected.items():
 for f in functions:
  o=getattr(getattr(Gio,cls),f)
  row={'api':cls+'.'+f,'symbol':o.get_symbol(),'return':info(o.get_return_type()),'transfer':o.get_caller_owns(),'nullable_return':o.may_return_null(),'throws':o.can_throw_gerror(),'args':[]}
  for a in o.get_arguments():
   row['args'].append({'name':a.get_name(),'type':info(a.get_type()),'ownership':a.get_ownership_transfer(),'direction':a.get_direction(),'nullable':a.may_be_null(),'scope':a.get_scope(),'closure':a.get_closure(),'destroy':a.get_destroy()})
  try:
   if f.endswith('_finish'): raise ValueError('must pair with async start and scheduling')
   if any(a['direction']!=0 for a in row['args']): raise ValueError('out/array/length needs semantic mapping')
   if any(a['scope'] or a['type']['kind']=='CallbackInfo' for a in row['args']): raise ValueError('callback lifetime has metadata, delivery policy absent')
   if f=='disconnect': raise ValueError('callback subscription handle must pair with connect')
   args=[]; refs=set()
   if o.is_method():
    refs.add(k(cls)); args.append('self: borrow<'+k(cls)+'>')
   for a in row['args']:
    val=rt(a['type'],a['ownership'],a['nullable'],False)
    if a['type']['kind'] in ('ObjectInfo','InterfaceInfo'): refs.add(k(a['type']['name'].split(':')[1]))
    args.append(k(a['name'])+': '+val)
   ret=rt(row['return'],row['transfer'],row['nullable_return'],True)
   if row['return']['kind'] in ('ObjectInfo','InterfaceInfo'): refs.add(k(row['return']['name'].split(':')[1]))
   if row['throws']: ret='result<'+(ret or '_')+', string>'
   decl=k(cls)+'-'+k(f)+': func('+', '.join(args)+')'+(' -> '+ret if ret else '')+';'
   resources.update(refs); declarations.append(decl); row['projection']=decl
  except ValueError as e: row['blocked']=str(e)
  rows.append(row)
pathlib.Path('gir-candidate.wit').write_text('package cavetto:gio-probe;\ninterface native {\n'+''.join('    resource '+r+';\n' for r in sorted(resources))+''.join('    '+d+'\n' for d in declarations)+'}\nworld probe { import native; }\n')
# A projection is only a candidate, not safe exposure or verified Component binding.
tests={}
def require(cond,text):
 assert cond,text
 tests[text]=True
with tempfile.TemporaryDirectory() as tmp:
 p=pathlib.Path(tmp)/'data.txt'; p.write_bytes(b'cavetto')
 f=Gio.File.new_for_path(str(p)); require(f.get_basename()=='data.txt','filename')
 require(f.query_exists(None),'bool resource method')
 stream=f.read(None); del f; gc.collect()
 data=stream.read_bytes(7,None); require(data.get_data()==b'cavetto','owned stream and boxed data after parent wrapper dropped')
 require(stream.close(None),'explicit resource close')
 f=Gio.File.new_for_path(str(p)); info_obj=f.query_info('standard::size',Gio.FileQueryInfoFlags.NONE,None)
 require(info_obj.get_size()==7,'complex object FileInfo')
 result=f.load_contents(None); require(bytes(result[1])==b'cavetto','out array and data length')
 callback_threads=[]; current=threading.get_ident(); c=Gio.Cancellable.new()
 h=c.connect(lambda *args:callback_threads.append(threading.get_ident()))
 th=threading.Thread(target=c.cancel); th.start(); th.join()
 require(len(callback_threads)==1 and callback_threads[0]!=current,'callback runs on cancelling worker thread')
 c.disconnect(h); c.reset(); c.cancel(); require(len(callback_threads)==1,'disconnect prevents future callbacks')
 def async_read(cancel):
  loop=GLib.MainLoop(); out=[]
  def complete(source, res):
   try: out.append(('ok',source.read_finish(res)))
   except GLib.Error as e: out.append(('error',e.matches(Gio.io_error_quark(),Gio.IOErrorEnum.CANCELLED)))
   out.append(threading.get_ident()); loop.quit()
  timer=GLib.timeout_add_seconds(3,lambda:(loop.quit(),False)[1])
  f.read_async(GLib.PRIORITY_DEFAULT,cancel,complete)
  loop.run(); GLib.source_remove(timer)
  return out
 done=async_read(None)
 require(len(done)==2 and done[0][0]=='ok' and done[1]==current,'async completion on initiating main context')
 require(done[0][1].read_bytes(7,None).get_data()==b'cavetto','async result transferred')
 cancelled=Gio.Cancellable.new(); cancelled.cancel()
 done=async_read(cancelled)
 require(len(done)==2 and done[0]==('error',True),'cancelled async result')
 # Cancellable's returned reference managed by PyGObject, weak notify checks finalization.
 obj=Gio.Cancellable.new(); finalized=[]; weak=obj.weak_ref(lambda: finalized.append(True))
 del obj; gc.collect(); require(finalized==[True],'native object finalization')
 c=Gio.Cancellable.new()
 lib=ctypes.CDLL('libgio-2.0.so.0'); lib.g_cancellable_new.restype=ctypes.c_void_p
 lib.g_cancellable_is_cancelled.argtypes=[ctypes.c_void_p]; lib.g_cancellable_is_cancelled.restype=ctypes.c_int
 native=lib.g_cancellable_new()
 gobj=ctypes.CDLL('libgobject-2.0.so.0'); gobj.g_object_unref.argtypes=[ctypes.c_void_p]
 stats={}
 for key,fn in [('pygobject',c.is_cancelled),('ctypes',lambda:lib.g_cancellable_is_cancelled(native))]:
  out=[]
  for r in range(8):
   n=200000; t=time.perf_counter_ns(); count=sum(fn() for _ in range(n)); d=(time.perf_counter_ns()-t)/n
   assert count==0
   if r:out.append(d)
  stats[key]={'samples_ns':out,'median_ns':statistics.median(out)}
 gobj.g_object_unref(native)
out={'selected':len(rows),'candidate':len(declarations),'blocked':len(rows)-len(declarations),'tests':tests,'timing':stats,'rows':rows,'limits':'Raw WIT candidate is not validated by wasm-tools; projection lacks thread, permission, subtype and release adapter; runtime tests use native GIO via PyGObject, not WASM.'}
pathlib.Path('gir-results.json').write_text(json.dumps(out, indent=2))
print(json.dumps({k:v for k,v in out.items() if k!='rows'},indent=2))
