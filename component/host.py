import json,time,threading,statistics,pathlib,tempfile
from wasmtime import Engine,Store
from wasmtime.component import Component,Linker,ResourceType,ResourceHost
import gi
gi.require_version("Gio","2.0")
from gi.repository import Gio,GLib
owner=threading.get_ident(); slots={}; dropped=[]; next_id=1; callbacks=[]
def check():
    if threading.get_ident()!=owner: raise RuntimeError("wrong thread")
def alloc(ty,obj):
    global next_id
    check(); i=next_id;next_id+=1;slots[i]=(ty,obj);return ResourceHost.own(i,ty)
def get(store,res,ty):
    check(); h=res.to_host(store); t,obj=slots[h.rep];assert t==ty;return obj
def new(_): return alloc(1,Gio.Cancellable.new())
def cancel(s,r): get(s,r,1).cancel()
def cancelled(s,r): return get(s,r,1).is_cancelled()
def subscribe(s,r):
    c=get(s,r,1); entry=[c,0,0]
    def callback(*_): entry[2]+=1;callbacks.append(entry[2])
    entry[1]=c.connect(callback)
    return alloc(2,entry)
def count(s,r): return get(s,r,2)[2]
def drop(_,i):
    check(); ty,obj=slots.pop(i);dropped.append(ty)
    if ty==2:obj[0].disconnect(obj[1])
    if ty==3 and obj[1]==0:obj[0].cancel()
def start(_,pre_cancel):
    c=Gio.Cancellable.new(); e=[c,0,b'']
    if pre_cancel:c.cancel()
    def complete(src,res):
        try: _, data, _=src.load_contents_finish(res);e[1]=1;e[2]=bytes(data)
        except GLib.Error as err:e[1]=2 if err.matches(Gio.io_error_quark(),Gio.IOErrorEnum.CANCELLED) else 3
    fixture.load_contents_async(c,complete);return alloc(3,e)
def poll(s,r):
    e=get(s,r,3)
    if e[1]==0:GLib.MainContext.default().iteration(True)
    return e[1]
def data(s,r):return get(s,r,3)[2]
with tempfile.TemporaryDirectory() as tmp:
    path=pathlib.Path(tmp)/'fixture';path.write_bytes(b'cavetto');fixture=Gio.File.new_for_path(str(path))
    engine=Engine();store=Store(engine);component=Component.from_file(engine,'component.wasm');linker=Linker(engine)
    with linker.root() as root:
        with root.add_instance('cavetto:semantic-probe/native@0.1.0') as api:
            for name,ty in [('cancellation',1),('subscription',2),('read-task',3)]:api.add_resource(name,ResourceType.host(ty),drop)
            for name,fn in [('create-cancellation',new),('[method]cancellation.cancel',cancel),('[method]cancellation.cancelled',cancelled),('[method]cancellation.subscribe',subscribe),('[method]subscription.count',count),('start-read',start),('[method]read-task.poll',poll),('[method]read-task.data',data)]:api.add_func(name,fn)
    instance=linker.instantiate(store,component);verify=instance.get_func(store,'verify');mask=verify(store);verify.post_return(store)
    assert mask==15 and not slots and sorted(dropped)==[1,2,3,3] and callbacks==[1],(mask,slots,dropped,callbacks)
    bench=instance.get_func(store,'bench');samples=[]
    for r in range(8):
        t=time.perf_counter_ns();v=bench(store,10000);bench.post_return(store);d=(time.perf_counter_ns()-t)/10000
        assert v==0 and not slots
        if r:samples.append(d)
    result={'mask':mask,'destructions':dropped,'native_callbacks':callbacks,'ns_per_call':samples,'median_ns':statistics.median(samples),'adapter_lines':sum(bool(x.strip()) for x in pathlib.Path(__file__).read_text().splitlines()[:37]),'note':'actual Wasmtime Component Model through Python/GIO host; not native Rust performance'}
    print(json.dumps(result));pathlib.Path('component-result.json').write_text(json.dumps(result,indent=2))
