import gi,os,pathlib
gi.require_version("Gio","2.0")
from gi.repository import Gio,GLib
from wasmtime import Engine,Store
from wasmtime.component import Component,Linker,ResourceHost,ResourceType
slots={};nextid=1;dropped=[]
def alloc(ty,obj):
 global nextid
 n=nextid;nextid+=1;slots[n]=(ty,obj);return ResourceHost.own(n,ty)
def get(s,res,ty=None):
 if res is None:return None
 t,obj=slots[res.to_host(s).rep];assert ty is None or ty==t;return obj
def drop(s,n):
 t,obj=slots.pop(n);dropped.append(t)
def read(s,f,c):
 try:return alloc(4,get(s,f,2).read(get(s,c,1)))
 except GLib.Error as e:return str(e)
def close(s,r,c):
 try:return get(s,r,5).close(get(s,c,1))
 except GLib.Error as e:return str(e)
def info(s,r):
 try:return alloc(3,get(s,r,2).query_info("standard::name,standard::size",Gio.FileQueryInfoFlags.NONE,None))
 except GLib.Error as e:return str(e)
def view(s,r):return alloc(5,get(s,r,4))
funcs={
 'file-new-for-path':lambda s,p:alloc(2,Gio.File.new_for_path(os.fsdecode(p))),
 'file-get-path':lambda s,r:os.fsencode(get(s,r,2).get_path()),
 'file-get-basename':lambda s,r:os.fsencode(get(s,r,2).get_basename()),
 'file-query-exists':lambda s,r,c:get(s,r,2).query_exists(get(s,c,1)),
 'file-read':read,'input-stream-close':close,
 'cancellable-new':lambda s:alloc(1,Gio.Cancellable.new()),
 'cancellable-cancel':lambda s,r:get(s,r,1).cancel(),
 'cancellable-is-cancelled':lambda s,r:get(s,r,1).is_cancelled(),
 'file-info-get-size':lambda s,r:get(s,r,3).get_size(),
 'file-info-get-name':lambda s,r:os.fsencode(get(s,r,3).get_name()),
 'file-info-for':info,'file-stream-view':view
}
pathlib.Path('fixture.txt').write_bytes(b'cavetto')
engine=Engine();store=Store(engine);component=Component.from_file(engine,'component.wasm');linker=Linker(engine)
with linker.root() as root:
 with root.add_instance('cavetto:gio-probe/native') as api:
  for i,k in enumerate(['cancellable','file','file-info','file-input-stream','input-stream'],1):api.add_resource(k,ResourceType.host(i),drop)
  for k,v in funcs.items():api.add_func(k,v)
inst=linker.instantiate(store,component);f=inst.get_func(store,'verify')
v=f(store);f.post_return(store);assert v==11 and not slots,(v,slots)
print('PASS_GIR_PROJECTED_RUNTIME 11/11 candidate declarations called, 2 additional manual interface functions, dropped=',dropped)
