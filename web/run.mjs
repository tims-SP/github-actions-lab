import {chromium,firefox,webkit} from "playwright";
let ok=true;
for(const [name,engine] of Object.entries({chromium,firefox,webkit})){
 const b=await engine.launch({headless:true});
 try{
  const p=await b.newPage();p.on("console",m=>console.log(name,m.text()));p.on("pageerror",e=>console.log(name,"PAGE_ERROR",e.message));
  await p.goto("http://127.0.0.1:8000/web/index.html");
  await p.waitForFunction(()=>window.done,{timeout:120000});
  const r=await p.evaluate(()=>({core:window.coreResult,jco:window.jcoResult,error:window.error,jcoError:window.jcoError}));console.log("BROWSER_RESULT",name,JSON.stringify(r));if(!r.core||!r.jco)ok=false;
 }catch(e){console.error(name,e);ok=false}finally{await b.close()}
}
if(!ok)process.exit(1);
