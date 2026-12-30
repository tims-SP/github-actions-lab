export let slots=0,encoded=[];
export function makeEncoder(){return new TextEncoder()}
export class TextEncoder{
 constructor(){slots++;this.obj=new globalThis.TextEncoder()}
 encoding(){return this.obj.encoding}
 encode(input){const obj=this.obj.encode(input);encoded=Array.from(obj);return Uint8Array.wrap(obj)}
 [Symbol.dispose](){slots--;console.log("DROP",this.constructor.name,slots)}
}
export class Uint8Array{
 static wrap(obj){const v=Object.create(Uint8Array.prototype);slots++;v.obj=obj;return v}
 constructor(opts){slots++;if(!opts)this.obj=new globalThis.Uint8Array();else if(opts.tag==="length")this.obj=new globalThis.Uint8Array(opts.val);else if(opts.tag==="uint8-array"){this.obj=new globalThis.Uint8Array(opts.val.obj);opts.val[Symbol.dispose]()}else if(opts.tag==="array-buffer"){const [buf,off,len]=opts.val;this.obj=new globalThis.Uint8Array(buf.obj,off,len);buf[Symbol.dispose]()}else throw Error("invalid constructor")}
 fill(v,s,e){this.obj.fill(v,s,e);return Uint8Array.wrap(this.obj)}
 buffer(){return ArrayBuffer.wrap(this.obj.buffer)}
 length(){return this.obj.length}
 byteOffset(){return this.obj.byteOffset}
 byteLength(){return this.obj.byteLength}
 at(i){return this.obj.at(i)}
 copyWithin(t,s,e){this.obj.copyWithin(t,s,e);return Uint8Array.wrap(this.obj)}
 set(src,o){if(src.tag==="list")this.obj.set(src.val,o);else{this.obj.set(src.val.obj,o);src.val[Symbol.dispose]()}}
 slice(b,e){return Uint8Array.wrap(this.obj.slice(b,e))}
 subarray(b,e){return Uint8Array.wrap(this.obj.subarray(b,e))}
 values(){return this.obj.slice()}
 getIndex(i){return this.obj[i]}
 setIndex(i,v){this.obj[i]=v}
 [Symbol.dispose](){slots--;console.log("DROP",this.constructor.name,slots)}
}
export class ArrayBuffer{
 static wrap(obj){const v=Object.create(ArrayBuffer.prototype);slots++;v.obj=obj;return v}
 constructor(length,options){slots++;this.obj=new globalThis.ArrayBuffer(length,options?{maxByteLength:options.maxByteLength}:undefined)}
 byteLength(){return this.obj.byteLength}
 slice(begin,end){return ArrayBuffer.wrap(this.obj.slice(begin,end))}
 [Symbol.dispose](){slots--;console.log("DROP",this.constructor.name,slots)}
}
