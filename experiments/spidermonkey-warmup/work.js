// Pure target functions, mock and real inputs use identical factory; no host calls.
function make(n, seed, mismatch) {
  const a=[];
  for(let i=0;i<n;i++){
    const id=(i*17+seed)%10007, size=(i*31+seed)%2048, active=(i%3!==0), name="file"+id;
    a.push(mismatch?{name,active,size,id}:{id,size,active,name});
  }
  return a;
}
function scan(a){let s=0;for(let i=0;i<a.length;i++){const x=a[i];if(x.active)s=(s+x.size+x.id)|0;}return s;}
function reduce(a){let s={total:0,count:0};for(let i=0;i<a.length;i++){const x=a[i];if(x.active)s={total:s.total+x.size,count:s.count+1};}return s.total+s.count;}
function filter(a){let s=0;const b=a.filter(x=>x.active&&x.size>512).map(x=>x.id+x.name.length);for(let i=0;i<b.length;i++)s+=b[i];return s;}
const [kind,w,shape,gcMode]=scriptArgs;
const fn={scan,reduce,filter}[kind], mock=make(512,19,shape==="mismatch"), real=make(512,71,false);
const times=[];let sink=0;const start=performance.now();
for(let i=0;i<Number(w);i++)sink=(sink+fn(mock))|0;
const warm=performance.now()-start;
let gcMs=0;if(gcMode==="gc"){const t=performance.now();gc();gcMs=performance.now()-t;}
let first;
for(let i=0;i<64;i++){const t=performance.now();const x=fn(real);times.push(performance.now()-t);if(i===0)first=x;else if(x!==first)throw Error("inconsistent result");}
const hotStart=performance.now();for(let i=0;i<2048;i++)sink=(sink+fn(real))|0;
const hot=performance.now()-hotStart;
print(JSON.stringify({kind,w:Number(w),shape,gcMode,warm_ms:warm,gc_ms:gcMs,first_ms:times[0],first8_ms:times.slice(0,8).reduce((a,b)=>a+b,0),first64_ms:times.reduce((a,b)=>a+b,0),hot_ms:hot,checksum:first,sink,times,options:typeof getJitCompilerOptions==="function"?getJitCompilerOptions():null}));