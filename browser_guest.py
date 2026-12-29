# Standard Core WASM, generated with standard instruction encoding because no compiler is present.
from pathlib import Path
def u(v):
 a=[]
 while v>127:a.append((v&127)|128);v>>=7
 return bytes(a+[v])
def n(v):return u(len(v))+v.encode()
def vec(*a):return u(len(a))+b''.join(a)
def sec(i,b):return bytes([i])+u(len(b))+b
def fn(p,r):return b'\x60'+vec(*([b'\x7f']*p))+vec(*([b'\x7f']*r))
def imp(v,t):return n('host')+n(v)+b'\x00'+u(t)
def exp(v,i):return n(v)+b'\x00'+u(i)
def body(c,loc=0):
 b=(vec(u(loc)+b'\x7f') if loc else b'\x00')+c+b'\x0b'
 return u(len(b))+b
g=lambda i:b'\x20'+u(i)
s=lambda i:b'\x21'+u(i)
c=lambda i:b'\x41'+u(i)
call=lambda i:b'\x10'+u(i)
loop=c(0)+s(2)+b'\x02\x40\x03\x40'+g(2)+g(1)+b'\x4f\x0d\x01'+g(0)+call(0)+s(0)+g(2)+c(1)+b'\x6a'+s(2)+b'\x0c\x00\x0b\x0b'+g(0)
out=b'\0asm\x01\0\0\0'+sec(1,vec(fn(1,1),fn(2,1),fn(1,0),fn(0,1)))+sec(2,vec(imp('step',0),imp('dispatch',1)))+sec(3,vec(u(1),u(1),u(2),u(3)))+sec(6,vec(b'\x7f\x01\x41\x00\x0b'))+sec(7,vec(exp('run',2),exp('invoke',3),exp('onEvent',4),exp('eventCount',5)))+sec(10,vec(body(loop,1),body(g(0)+g(1)+call(1)),body(b'\x23\x00'+g(0)+b'\x6a\x24\x00'),body(b'\x23\x00')))
Path('browser-guest.wasm').write_bytes(out)
