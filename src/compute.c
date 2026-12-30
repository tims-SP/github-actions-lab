#include <stdint.h>
static uint32_t table[65536];
uint32_t mix(uint32_t n) {
 uint32_t x=123456789u;
 for(uint32_t i=0;i<n;i++){x^=x<<13;x^=x>>17;x^=x<<5;x+=i;}
 return x;
}
uint32_t memory_work(uint32_t n) {
 for(uint32_t i=0;i<65536;i++)table[i]=i^0x9e3779b9u;
 uint32_t x=123456789u;
 for(uint32_t i=0;i<n;i++){x^=x<<13;x^=x>>17;x^=x<<5;uint32_t k=x&65535;table[k]+=i^x;x+=table[k];}
 return x^table[x&65535];
}
uint32_t float_work(uint32_t n) {
 double x=.34567,y=.76543;
 for(uint32_t i=0;i<n;i++){double a=x*x-y*y+.625; y=2.*x*y+.125; x=a; if(x*x+y*y>4.){x=.34567+(double)(i&255)/1024.;y=.76543;}}
 return (uint32_t)((x+4.)*100000.)^((uint32_t)((y+4.)*100000.)<<10);
}
