const SQL=await globalThis.initSqlJs({locateFile:f=>"/node_modules/sql.js/dist/"+f});
const temp=new SQL.Database();
const version=temp.exec("select sqlite_version()")[0].values[0][0];
temp.close();
const versionNum=version.split(".").reduce((n,v)=>n*1000+Number(v),0);
const schema=await (await fetch("/generated/abi.json")).json();
const raw=await (await fetch("/core.wasm")).arrayBuffer();
const check=(ok,why)=>{if(!ok)throw Error(why)};
const codec=new TextEncoder(),decoder=new TextDecoder("utf-8",{fatal:true});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
function provider(){
 const resources=new Map();let next=0;
 const alloc=(type,value)=>{const id=++next;resources.set(id,{type,value});return id};
 const get=(id,type)=>{const r=resources.get(id);check(r&&r.type===type,"invalid handle");return r.value};
 const drop=(id,type)=>{const v=get(id,type);if(type===1)v.close();resources.delete(id)};
 const task=(ms)=>({deadline:performance.now()+ms,cancelled:false});
 const api={
 "sqlite3-libversion-number":()=>versionNum,
 "sqlite3-threadsafe":()=>0, // browser SQL.js single-threaded, not native SQLite threadsafe
 "sqlite3-libversion":()=>version,
 "sqlite3-errstr":x=>x?"SQL error":"OK", // capability fixture
 "db-open":()=>alloc(1,new SQL.Database()),
 "db-exec-count":(id,sql)=>{try{const r=get(id,1).exec(sql);return {tag:0,value:r.reduce((n,v)=>n+v.values.length,0)}}catch{return {tag:1,value:1}}},
 "sqlite-status":()=>({tag:0,value:[0n,0n]}), // not provided by SQL.js public API
 "sqlite3-sleep":ms=>{let t=performance.now()+ms;while(performance.now()<t){}return ms}, // test only, not production
 "sqlite3-sleep-async":ms=>alloc(2,task(ms)),
 "zlib-version":()=>"browser-crc32", // fixture, not native zlib
 "compress-bound":n=>n+(n>>12n)+(n>>14n)+(n>>25n)+13n,
 "crc32":(initial,b)=>BigInt(globalThis.CRC32.buf(b,Number(initial))>>>0),
 "task-poll":id=>{const t=get(id,2);return t.cancelled?2:performance.now()>=t.deadline?1:0},
 "task-cancel":id=>{const t=get(id,2);if(performance.now()<t.deadline)t.cancelled=true},
 "[resource-drop]db":id=>drop(id,1),
 "[resource-drop]task":id=>drop(id,2)
 };
 return {api,resources};
}
async function rawMode(){
 const {api,resources}=provider();
 let instance;
 const view=()=>new DataView(instance.exports.memory.buffer);
 const bytes=(p,n)=>{check(p>=0&&n>=0&&p+n<=instance.exports.memory.buffer.byteLength,"bounds");return new Uint8Array(instance.exports.memory.buffer,p,n)};
 const imp={};
 for(const d of schema.functions){
  imp[d.name]=(...args)=>{
   let i=0;const typed=d.params.map(t=>{
    if(t.kind==="string"||t.kind==="list<u8>"){const p=args[i++]>>>0,n=args[i++]>>>0;let b=bytes(p,n);return t.kind==="string"?decoder.decode(b):b;}
    return args[i++];
   });
   const r=api[d.name](...typed),t=d.result;
   if(t.kind==="string"){const b=codec.encode(r),p=instance.exports.cabi_realloc(0,0,1,b.length);bytes(p,b.length).set(b);const v=view();v.setUint32(args[i],p,true);v.setUint32(args[i]+4,b.length,true);return;}
   if(t.kind==="result"){const p=args[i]>>>0,v=view();bytes(p,t.size).fill(0);v.setUint8(p,r.tag);if(!r.tag&&t.ok.kind==="record"){r.value.forEach((x,j)=>v.setBigInt64(p+t.offset+t.ok.offsets[j],x,true));}else v.setInt32(p+t.offset,r.value,true);return;}
   return r;
  };
 }
 const m=await WebAssembly.compile(raw);
 const declared=WebAssembly.Module.imports(m);check(declared.length===schema.functions.length&&declared.every(i=>i.module===schema.module&&Object.hasOwn(imp,i.name)),"imports");
 instance=await WebAssembly.instantiate(m,{[schema.module]:imp});
 return {e:instance.exports,resources,mode:"core"};
}
async function jcoMode(){
 const {api,resources}=provider();
 class Db{constructor(id){this.id=id;}[Symbol.dispose](){api["[resource-drop]db"](this.id)}}
 class Task{constructor(id){this.id=id;}[Symbol.dispose](){api["[resource-drop]task"](this.id)}}
 const camel=n=>n.replace(/-([a-z])/g,(_,c)=>c.toUpperCase());
 const imports={Db,Task};
 for(const d of schema.functions){
  if(d.name.startsWith("["))continue;
  imports[camel(d.name)]=(...xs)=>{
   const a=xs.map((v,i)=>d.params[i].kind==="handle"?v.id:v);
   const r=api[d.name](...a);
   if(d.result.kind==="handle")return new (d.result.resource===1?Db:Task)(r);
   if(d.result.kind==="result"){if(r.tag)throw r.value;return d.result.ok.kind==="record"?{current:r.value[0],high:r.value[1]}:r.value;}
   return r;
  };
 }
 const {instantiate}=await import("/transpiled/component.js");
 const e=await instantiate(async path=>WebAssembly.compile(await (await fetch("/transpiled/"+path)).arrayBuffer()),{[schema.module]:imports,"cavetto:generated/native":imports});
 return {e,resources,mode:"jco"};
}
async function run(make){
 const {e,resources,mode}=await make();
 const call=(n,...a)=>(e[n]||e[n.replace(/-([a-z])/g,(_,c)=>c.toUpperCase())])(...a);
 check(call("verify")===12&&resources.size===0,"verify");
 for(const expected of [1,2]){check(call("task-start")===0,"task start");if(expected===2)call("task-cancel");let s=0;for(let i=0;i<1000&&!s;i++){s=call("task-poll");if(!s)await sleep(2)}check(s===expected,"task status");call("task-drop");check(resources.size===0,"resource cleanup");}
 console.log("PASS_BROWSER_RUNTIME "+mode+" count=12 active=0");
 let result={mode};
 for(const complex of [false,true]){
  const n=complex?20000:100000, samples=[];
  for(let i=0;i<8;i++){const st=performance.now();const value=call(complex?"bench-complex":"bench",n);const ns=(performance.now()-st)*1e6/n;check(value===BigInt(n)*(complex?BigInt(version.length):BigInt(versionNum)),"checksum");if(i)samples.push(ns)}
  samples.sort((a,b)=>a-b);result[complex?"complex":"scalar"]=samples[3];console.log("PASS_BROWSER_BENCH "+mode+" complex="+complex+" ns="+samples[3]+" samples="+JSON.stringify(samples));
 }
 return result;
}
try{const core=await run(rawMode);window.coreResult=core;try{window.jcoResult=await run(jcoMode)}catch(e){window.jcoError=e.stack;console.error("JCO_FAIL",e.stack)}window.done=true}catch(e){window.error=e.stack;window.done=true;console.error(e.stack)}
