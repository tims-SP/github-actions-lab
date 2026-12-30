export let slots=0,encoded=[];
export function makeEncoder(){return new TextEncoder()}
export class TextEncoder{
 constructor(){slots++;this.obj=new globalThis.TextEncoder()}
 encoding(){return this.obj.encoding}
 encode(input){const obj=this.obj.encode(input);encoded=Array.from(obj);return Uint8Array.wrap(obj)}
 [Symbol.dispose](){slots--}
}
export class Uint8Array{
 static wrap(obj){const v=Object.create(Uint8Array.prototype);slots++;v.obj=obj;return v}
 constructor(opts){slots++;this.obj=new globalThis.Uint8Array(0)}
 [Symbol.dispose](){slots--}
}
export class ArrayBuffer{
 static wrap(obj){const v=Object.create(ArrayBuffer.prototype);slots++;v.obj=obj;return v}
 constructor(length,options){slots++;this.obj=new globalThis.ArrayBuffer(length,options?{maxByteLength:options.maxByteLength}:undefined)}
 byteLength(){return this.obj.byteLength}
 slice(begin,end){return ArrayBuffer.wrap(this.obj.slice(begin,end))}
 [Symbol.dispose](){slots--}
}
