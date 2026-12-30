import ctypes, json, pathlib, sys, time, threading, statistics
from wasmtime import Engine,Store
from wasmtime.component import Component,Linker,ResourceType,ResourceHost
lib=ctypes.CDLL(str(pathlib.Path(sys.argv[1]).resolve()));D=lib.cav_dispatch;D.argtypes=[ctypes.c_uint32,ctypes.c_uint32];D.restype=ctypes.c_uint64
assert D(0,0)==1
worker=[];t=threading.Thread(target=lambda:worker.append(D(0,0)));t.start();t.join();assert worker==[0]
def rep(s,r):return r.to_host(s).rep
def drop(_,i):D(7,i)
def open_(_):return ResourceHost.own(D(1,0),1)
def start(_):return ResourceHost.own(D(8,0),3)
def sub(s,r):return ResourceHost.own(D(4,rep(s,r)),2)
def method(op):return lambda s,r:D(op,rep(s,r))
def void(op):
 def f(s,r):D(op,rep(s,r))
 return f
# Python Wasmtime Record value needs the actual record type; use Record wrapper if available.
from wasmtime.component import Record
def inspect(s,r):
 h=rep(s,r);v=Record();v.value=D(2,h);v.stamp=D(3,h);v.label="cavetto";return v
engine=Engine();store=Store(engine);comp=Component.from_file(engine,'component.wasm');linker=Linker(engine)
with linker.root() as root:
 with root.add_instance('cavetto:matrix/native@0.1.0') as api:
  for name,t in [('source',1),('subscription',2),('task',3)]:api.add_resource(name,ResourceType.host(t),drop)
  for name,fn in [('open',open_),('start',start),('active',lambda _:D(12,0)),('owner-thread',lambda _:bool(D(0,0))),('[method]source.value',method(2)),('[method]source.inspect',inspect),('[method]source.subscribe',sub),('[method]source.emit',method(5)),('[method]subscription.count',method(6)),('[method]task.poll',method(9)),('[method]task.trigger',void(10)),('[method]task.cancel',void(11))]:api.add_func(name,fn)
inst=linker.instantiate(store,comp)
def call(name,*args):
 f=inst.get_func(store,name);v=f(store,*args);f.post_return(store);return v
mask=call('verify-sync');assert mask==127,mask
for expected,action in [(1,'task-trigger'),(2,'task-cancel')]:
 assert call('begin-task')==0
 call(action)
 for _ in range(500):
  status=call('task-poll')
  if status:break
  time.sleep(.002)
 assert status==expected,(expected,status);call('task-drop');assert D(12,0)==0
result={'mask':mask,'native_worker_rejected':True,'completion':1,'inflight_cancellation':2,'remaining':D(12,0)}
print('PASS_COMPONENT_PY',json.dumps(result));pathlib.Path('python-result.json').write_text(json.dumps(result,indent=2))
for name,ops in [('bench',[2]),('bench-record',[2,3])]:
 n=30000; native=[]; wasm=[]
 for i in range(6):
  h=D(1,0);t=time.perf_counter_ns();total=0
  for _ in range(n):
   total+=D(2,h)
   if len(ops)>1:D(3,h)
  a=(time.perf_counter_ns()-t)/n;D(7,h)
  t=time.perf_counter_ns();v=call(name,n);b=(time.perf_counter_ns()-t)/n
  assert v==total and D(12,0)==0
  if i:native.append(a);wasm.append(b)
 result[name]={'direct_ctypes_ns':statistics.median(native),'component_python_ns':statistics.median(wasm),'samples':{'direct':native,'component':wasm}}
print('PASS_BENCH_PY',json.dumps(result));pathlib.Path('python-result.json').write_text(json.dumps(result,indent=2))
