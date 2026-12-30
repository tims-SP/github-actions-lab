let slots=0;
export const active=()=>slots;
export const ownerThread=()=>typeof document==="object";
export function open(){return new Source()}
export function start(){return new Task()}
export class Source {
  constructor(){slots++;this.blob=new Blob(["cavetto"]);this.events=new EventTarget();this.subs=new Set();}
  value(){return BigInt(this.blob.size)}
  inspect(){return {value:this.value(),stamp:BigInt(Math.max(1,Math.round(performance.now()*1000))),label:"cavetto"}}
  subscribe(){const s=new Subscription(this.events,this.subs);this.subs.add(s);return s}
  emit(){let n=0;for(const s of this.subs)n-=s.count();this.events.dispatchEvent(new Event("cavetto"));for(const s of this.subs)n+=s.count();return n}
  [Symbol.dispose](){slots--}
}
export class Subscription {
  constructor(events,subs){slots++;this.events=events;this.subs=subs;this.n=0;this.callback=()=>{this.n++};events.addEventListener("cavetto",this.callback)}
  count(){return this.n}
  [Symbol.dispose](){this.events.removeEventListener("cavetto",this.callback);this.subs.delete(this);slots--}
}
export class Task {
  constructor(){
    slots++;this.status=0;this.abort=new AbortController();
    this.stream=new ReadableStream({start:c=>{this.controller=c}});
    this.reader=this.stream.getReader();
    this.reader.read().then(r=>{this.status=this.abort.signal.aborted?2:r.value?.length===7?1:3},()=>{this.status=this.abort.signal.aborted?2:3})
  }
  poll(){return this.status}
  trigger(){this.controller.enqueue(new TextEncoder().encode("cavetto"));this.controller.close()}
  cancel(){this.abort.abort();this.reader.cancel()}
  [Symbol.dispose](){if(!this.status)this.cancel();slots--}
}
