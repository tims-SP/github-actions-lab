async ({bytes})=>{
  const checks={}, samples={}; const assert=(name,cond)=>{if(!cond)throw Error(name);checks[name]=true};
  const table=new Map(), pending=new Map(), subscriptions=new Map();
  let next=1, wasm;
  const own=v=>{let h=next++;table.set(h,v);return h};
  const get=h=>{if(!table.has(h))throw Error('invalid resource');return table.get(h)};
  const start=p=>{let h=next++,e={state:0};pending.set(h,e);e.done=p.then(v=>{e.result=v;e.state=1},err=>{e.state=err.name==='AbortError'?-2:-1});return h};
  const dispatch=(op,h)=>{switch(op){
    case 1: return own(new Blob([new Uint8Array(h)]));
    case 2: return get(h).size;
    case 3: return own(get(h).slice(0,2));
    case 4: if(!table.delete(h))throw Error('double drop');return 0;
    case 5: return own(new EventTarget());
    case 6: {const target=get(h),fn=()=>wasm.onEvent(1);target.addEventListener('x',fn);let id=next++;subscriptions.set(id,{target,fn});return id}
    case 7: get(h).dispatchEvent(new Event('x'));return 0;
    case 8: {let e=subscriptions.get(h);if(!e)throw Error('invalid subscription');e.target.removeEventListener('x',e.fn);subscriptions.delete(h);return 0}
    case 9: return start(get(h).arrayBuffer().then(a=>a.byteLength));
    case 10: {let e=pending.get(h);if(!e)throw Error('invalid operation');if(!e.state)return -3;pending.delete(h);return e.state===1?e.result:e.state}
    case 11: return own(new AbortController());
    case 12: get(h).abort();return 0;
    case 13: return start(fetch('data:text/plain,cavetto',{signal:get(h).signal}).then(r=>r.text()).then(x=>x.length));
    case 14: return own(new DOMPoint(h,2,3,1));
    case 15: return get(h).matrixTransform(new DOMMatrix()).x;
    default:throw Error('unknown op');
  }};
  // Exactly two Blob handles and alternating dependent scalar work for comparison.
  const h1=own(new Blob(['a'])),h2=own(new Blob(['ab']));
  const step=h=>get(h).size===1?h2:h1;
  wasm=(await WebAssembly.instantiate(new Uint8Array(bytes),{host:{step,dispatch}})).instance.exports;
  const x=(a,b)=>wasm.invoke(a,b);
  let a=x(1,9);let sliced=x(3,a);x(4,a);
  assert('owned slice remains usable after dropping original',x(2,sliced)===2);
  try{x(2,a);throw Error('not rejected')}catch(e){assert('stale handle rejected',e.message==='invalid resource')}
  let e=x(5,0),listener=x(6,e);
  x(7,e);assert('real EventTarget calls guest callback',wasm.eventCount()===1);
  x(8,listener);x(7,e);assert('unsubscribe stops callbacks',wasm.eventCount()===1);
  let id=x(9,sliced);await pending.get(id).done;assert('real Blob async arrayBuffer',x(10,id)===2);
  let ctrl=x(11,0);x(12,ctrl);id=x(13,ctrl);await pending.get(id).done;assert('real fetch cancellation',x(10,id)===-2);
  let pt=x(14,17);assert('real complex DOMPoint matrix operation',x(15,pt)===17);
  const script='postMessage({blob: typeof Blob, document: typeof document, eventTarget:typeof EventTarget})';
  const workerURL=URL.createObjectURL(new Blob([script],{type:'text/javascript'}));
  const context=await new Promise((resolve,reject)=>{const w=new Worker(workerURL);w.onmessage=e=>{w.terminate();resolve(e.data)};w.onerror=reject});
  URL.revokeObjectURL(workerURL);
  assert('browser Worker availability differs from main context',context.document==='undefined'&&context.blob==='function'&&typeof document==='object');
  const n=1000000,reps=9;
  function bench(name,fn,count){let t=performance.now(),v=fn();let ns=(performance.now()-t)*1e6/count;if(!samples[name])samples[name]=[];samples[name].push(ns);return v}
  for(let r=-2;r<reps;r++){
    const cases=[['js_native_blob_handle',()=>{let h=h1;for(let i=0;i<n;i++)h=step(h);return h}],['core_wasm_to_browser_blob_handle',()=>wasm.run(h1,n)]];
    if(r%2)cases.reverse();
    for(const [name,fn] of cases){let v=bench(name,fn,n);if(v!==h1)throw Error('benchmark mismatch');if(r<0)samples[name].pop()}
  }
  let jscount=0;const je=new EventTarget();je.addEventListener('x',()=>jscount++);
  const ge=x(5,0),gl=x(6,ge),N=20000,event=new Event('x');
  // Both reuse Event instance; guest callback executes an actual wasm export.
  for(let r=-1;r<reps;r++){
    const test=[['js_event_callback',()=>{let b=jscount;for(let i=0;i<N;i++)je.dispatchEvent(event);return jscount-b}],['event_callback_into_wasm',()=>{let b=wasm.eventCount();const target=get(ge);for(let i=0;i<N;i++)target.dispatchEvent(event);return wasm.eventCount()-b}]];
    if(r%2)test.reverse();
    for(const [name,fn] of test){if(bench(name,fn,N)!==N)throw Error('event mismatch');if(r<0)samples[name].pop()}
  }
  x(8,gl);
  for(let r=-1;r<reps;r++){
    for(const via of (r%2?[true,false]:[false,true])){
      const name=via?'wasm_blob_async_handle':'js_blob_async',b=get(sliced),t=performance.now();let sum=0;
      for(let i=0;i<100;i++){
        if(via){let h=x(9,sliced);await pending.get(h).done;sum+=x(10,h)}else sum+=(await b.arrayBuffer()).byteLength;
      }
      if(sum!==200)throw Error('async mismatch');
      if(r>=0)(samples[name]??=[]).push((performance.now()-t)*1e6/100);
    }
  }
  for(const h of [h1,h2,sliced,e,ctrl,pt,ge])x(4,h);
  assert('all resources subscriptions and operations released',table.size===0&&subscriptions.size===0&&pending.size===0);
  return {checks,context,samples,medians:Object.fromEntries(Object.entries(samples).map(([k,v])=>[k,[...v].sort((a,b)=>a-b)[Math.floor(v.length/2)]])),userAgent:navigator.userAgent,units:'ns/operation',limits:'Real Chromium Core WASM imports and callbacks; manually authored adapter and guest, not upstream WebIDL-to-WIT or Component Model runtime.'};
}
